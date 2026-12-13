// investigatord — the project-investigation framework (ADR-0004).
//
// Roles (over NATS; split into separate processes later with no code change):
//
//	mapper  — scan the projects root, publish discovered + periodic refresh
//	probes  — tech/runtime/libs/docker/readme/git, each publishes paa.project.fact.<kind>
//	sink    — the single DB writer: fact.* -> POST to the PAA API data layer
//	all     — run everything in one process (default; still decoupled over NATS)
package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"github.com/nats-io/nats.go"

	"provengo/investigator/internal/bus"
	"provengo/investigator/internal/facts"
	"provengo/investigator/internal/probe"
	"provengo/investigator/internal/scan"
)

func env(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}

func projectsRoot() string {
	if v := os.Getenv("AGENT_BRIDGE_PROJECTS"); v != "" {
		return v
	}
	home, _ := os.UserHomeDir()
	return filepath.Join(home, "Programas")
}

// ---- probes registry ----------------------------------------------------------------

func registerProbes(nc *nats.Conn) {
	all := map[string]probe.Fn{
		"tech": func(p facts.Project) map[string]any {
			return map[string]any{"technologies": scan.Techs(p.Path)}
		},
		"runtime": func(p facts.Project) map[string]any {
			running, services, docker := scan.Runtime(p.Path)
			return map[string]any{"running": running, "services": services, "docker_available": docker}
		},
		"libs": func(p facts.Project) map[string]any {
			return map[string]any{"libraries": scan.Libs(p.Path, 40)}
		},
		"docker": func(p facts.Project) map[string]any {
			hasDockerfile, images := scan.Docker(p.Path)
			return map[string]any{"dockerfile": hasDockerfile, "images": images}
		},
		"readme": func(p facts.Project) map[string]any {
			return map[string]any{"description": scan.Readme(p.Path, 400)}
		},
		"git": func(p facts.Project) map[string]any {
			return map[string]any{"git": scan.Git(p.Path)}
		},
		"tests": func(p facts.Project) map[string]any {
			return map[string]any{"tests": scan.Tests(p.Path)}
		},
	}
	for kind, fn := range all {
		if err := probe.Register(nc, kind, fn); err != nil {
			log.Fatalf("probe %s: %v", kind, err)
		}
	}
	log.Printf("probes active: tech runtime libs docker readme git tests")
}

// ---- mapper -------------------------------------------------------------------------

func runMapper(nc *nats.Conn) {
	root := projectsRoot()
	interval, _ := time.ParseDuration(env("INVESTIGATOR_REFRESH", "90s"))
	publish := func(subject string) {
		entries, err := os.ReadDir(root)
		if err != nil {
			log.Printf("mapper read %s: %v", root, err)
			return
		}
		n := 0
		for _, e := range entries {
			if !e.IsDir() || len(e.Name()) == 0 || e.Name()[0] == '.' {
				continue
			}
			p := facts.Project{Name: e.Name(), Path: filepath.Join(root, e.Name())}
			b, _ := json.Marshal(p)
			_ = nc.Publish(subject, b)
			n++
		}
		log.Printf("mapper %s -> %d projects", subject, n)
	}
	publish(bus.SubjDiscovered)
	go func() {
		t := time.NewTicker(interval)
		defer t.Stop()
		for range t.C {
			publish(bus.SubjRefresh)
		}
	}()
	log.Printf("mapper watching %s every %s", root, interval)
}

// ---- sink (single DB writer, via the PAA API data layer) ----------------------------

func runSink(nc *nats.Conn) {
	apiBase := env("PAA_API", "http://127.0.0.1:8100")
	token := os.Getenv("AGENT_BRIDGE_TOKEN")
	client := &http.Client{Timeout: 10 * time.Second}
	// Queue group "sink": with several investigatord copies alive, each fact is
	// written once (by one sink), not once per copy. Guards the single-writer invariant.
	_, err := nc.QueueSubscribe(bus.SubjFactAll, "sink", func(m *nats.Msg) {
		var f facts.Fact
		if json.Unmarshal(m.Data, &f) != nil || f.Path == "" {
			return
		}
		body, _ := json.Marshal(map[string]any{
			"path": f.Path, "name": f.Project, "kind": f.Kind, "data": f.Data, "ts": f.TS,
		})
		req, _ := http.NewRequest(http.MethodPost, apiBase+"/api/v1/internal/project-facts", bytes.NewReader(body))
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("X-Internal-Token", token)
		resp, err := client.Do(req)
		if err != nil {
			log.Printf("sink POST %s/%s: %v", f.Project, f.Kind, err)
			return
		}
		resp.Body.Close()
		if resp.StatusCode >= 300 {
			log.Printf("sink %s/%s -> HTTP %d", f.Project, f.Kind, resp.StatusCode)
		}
	})
	if err != nil {
		log.Fatalf("sink subscribe: %v", err)
	}
	log.Printf("sink writing facts -> %s", apiBase)
}

// ---- main ---------------------------------------------------------------------------

func main() {
	role := flag.String("role", "all", "mapper | probes | sink | all")
	flag.Parse()

	nc, err := bus.Connect("investigatord-" + *role)
	if err != nil {
		log.Fatalf("nats connect (%s): %v", bus.URL(), err)
	}
	defer nc.Drain()
	log.Printf("investigatord role=%s connected to %s", *role, bus.URL())

	switch *role {
	case "mapper":
		runMapper(nc)
	case "probes":
		registerProbes(nc)
	case "sink":
		runSink(nc)
	case "all":
		registerProbes(nc)
		runSink(nc)
		runMapper(nc) // publish after subscribers are registered
	default:
		log.Fatalf("unknown role: %s", *role)
	}
	select {} // run until killed (supervisor handles reload/restart)
}

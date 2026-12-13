// investigatord — the project-investigation framework (ADR-0004).
//
// Roles (over NATS; split into separate processes later with no code change):
//
//	mapper  — scan the projects root, publish discovered + periodic refresh
//	probes  — tech/runtime/libs/docker/readme/git, each publishes paa.project.fact.<kind>
//	all     — run mapper + probes in one process (default; still decoupled over NATS)
//
// The DB writer (sink) lives in the PAA API now: a Python NATS consumer on
// paa.project.fact.* that persists through the data layer (ADR-0004).
package main

import (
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
			return map[string]any{"libraries": scan.Libs(p.Path, 200)}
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

var archivedClient = &http.Client{Timeout: 3 * time.Second}

// fetchArchived asks the PAA API which project directories are archived so the mapper can skip
// them (no discovered/refresh event -> no probe runs). On any error it returns an empty set, so a
// scan still probes everything: archiving is an optimization, never a hole that hides a project.
func fetchArchived() map[string]bool {
	base := env("INVESTIGATOR_API", "http://127.0.0.1:8100")
	set := map[string]bool{}
	resp, err := archivedClient.Get(base + "/api/v1/projects/archived-names")
	if err != nil {
		log.Printf("mapper archived fetch: %v (probing all)", err)
		return set
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		log.Printf("mapper archived fetch: HTTP %d (probing all)", resp.StatusCode)
		return set
	}
	var body struct {
		Names []string `json:"names"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&body); err != nil {
		log.Printf("mapper archived decode: %v (probing all)", err)
		return set
	}
	for _, n := range body.Names {
		set[n] = true
	}
	return set
}

func runMapper(nc *nats.Conn) {
	root := projectsRoot()
	interval, _ := time.ParseDuration(env("INVESTIGATOR_REFRESH", "90s"))
	publish := func(subject string) {
		entries, err := os.ReadDir(root)
		if err != nil {
			log.Printf("mapper read %s: %v", root, err)
			return
		}
		archived := fetchArchived()
		n, skipped := 0, 0
		for _, e := range entries {
			if !e.IsDir() || len(e.Name()) == 0 || e.Name()[0] == '.' {
				continue
			}
			if archived[e.Name()] {
				skipped++
				continue
			}
			p := facts.Project{Name: e.Name(), Path: filepath.Join(root, e.Name())}
			b, _ := json.Marshal(p)
			_ = nc.Publish(subject, b)
			n++
		}
		log.Printf("mapper %s -> %d projects (%d archived, skipped)", subject, n, skipped)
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

	// The sink (NATS fact.* -> Postgres) now lives in the PAA API as an in-process
	// Python consumer (ADR-0004): one owner of the schema, pooled writes, no HTTP
	// hop. investigatord is read-only: it maps projects and runs probes.
	switch *role {
	case "mapper":
		runMapper(nc)
	case "probes":
		registerProbes(nc)
	case "all":
		registerProbes(nc)
		runMapper(nc) // publish after subscribers are registered
	default:
		log.Fatalf("unknown role: %s", *role)
	}
	select {} // run until killed (supervisor handles reload/restart)
}

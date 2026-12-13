// Command bridge_supervisor keeps the agent-bridge alive and reloads it on change.
//
// It is a tiny host-side supervisor (stdlib only, like the bridge itself):
//   - starts the child command (default: python3 scripts/agent_bridge.py),
//     inheriting env, stdio and the subscription-CLI auth that lives on the host;
//   - watches one or more files (default: scripts/agent_bridge.py) and reloads the
//     child when any of them changes (edit the bridge -> it restarts itself);
//   - if the child exits on its own (crash), it respawns it after a short backoff.
//
// Usage:
//
//	go run scripts/bridge_supervisor.go [--watch PATH]... [--interval 1s] [-- CMD ARGS...]
//
// Signals: SIGINT/SIGTERM stop the supervisor and terminate the child cleanly.
package main

import (
	"log"
	"os"
	"os/exec"
	"os/signal"
	"syscall"
	"time"
)

type exitError struct{ s string }

func (e *exitError) Error() string { return e.s }

func mtimes(paths []string) map[string]time.Time {
	out := make(map[string]time.Time, len(paths))
	for _, p := range paths {
		if fi, err := os.Stat(p); err == nil {
			out[p] = fi.ModTime()
		}
	}
	return out
}

func changed(a, b map[string]time.Time) bool {
	if len(a) != len(b) {
		return true
	}
	for k, v := range b {
		if av, ok := a[k]; !ok || !av.Equal(v) {
			return true
		}
	}
	return false
}

func start(cmd []string) *os.Process {
	c := exec.Command(cmd[0], cmd[1:]...)
	c.Stdout, c.Stderr, c.Stdin = os.Stdout, os.Stderr, os.Stdin
	c.Env = os.Environ()
	// Put the child in its own process group so we can terminate the whole tree.
	// The investigator is launched as `sh -c 'exec go run ...'`, and `go run`
	// spawns a *separate* compiled binary; signalling only the child PID kills
	// `go run` but leaves that binary running, reparented to init — an orphan that
	// keeps subscribing to NATS and multiplies the fact-write load on every reload.
	// Grouping lets a single group-kill reap `go run` and its binary together.
	c.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	if err := c.Start(); err != nil {
		log.Fatalf("supervisor: cannot start child: %v", err)
	}
	log.Printf("supervisor: bridge up (pid %d)", c.Process.Pid)
	return c.Process
}

// terminate asks the child's whole process group to stop, escalating to SIGKILL
// after a grace period. Reaping happens via the caller's existing Wait goroutine.
// Negative pid => signal the process group led by p (see Setpgid in start).
func terminate(p *os.Process) {
	_ = syscall.Kill(-p.Pid, syscall.SIGTERM)
	go func() {
		time.Sleep(5 * time.Second)
		_ = syscall.Kill(-p.Pid, syscall.SIGKILL)
	}()
}

func main() {
	log.SetFlags(log.Ltime)
	args := os.Args[1:]
	var watch, cmd []string
	interval := time.Second
	for i := 0; i < len(args); i++ {
		switch {
		case args[i] == "--watch" && i+1 < len(args):
			watch = append(watch, args[i+1])
			i++
		case args[i] == "--interval" && i+1 < len(args):
			if d, err := time.ParseDuration(args[i+1]); err == nil {
				interval = d
			}
			i++
		case args[i] == "--":
			cmd = append(cmd, args[i+1:]...)
			i = len(args)
		}
	}
	if len(cmd) == 0 {
		cmd = []string{"python3", "scripts/agent_bridge.py"}
	}
	if len(watch) == 0 {
		watch = []string{"scripts/agent_bridge.py"}
	}

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	log.Printf("supervisor: watching %v (every %s); cmd: %v", watch, interval, cmd)

	// Crash-loop guard: a child that dies before healthyAfter is a "fast failure"
	// (usually a config error, e.g. missing AGENT_BRIDGE_TOKEN). Back off exponentially
	// and give up after maxFastFails in a row, so a misconfig fails loudly, not forever.
	const (
		healthyAfter = 5 * time.Second
		baseBackoff  = 2 * time.Second
		maxBackoff   = 30 * time.Second
		maxFastFails = 5
	)
	fastFails := 0

	for {
		startedAt := time.Now()
		proc := start(cmd)
		base := mtimes(watch)
		done := make(chan error, 1)
		go func() {
			st, err := proc.Wait()
			if err == nil && st != nil && !st.Success() {
				err = &exitError{st.String()}
			}
			done <- err
		}()
		tick := time.NewTicker(interval)

	inner:
		for {
			select {
			case <-stop:
				log.Println("supervisor: signal received, stopping")
				tick.Stop()
				terminate(proc)
				<-done
				return
			case err := <-done:
				tick.Stop()
				if time.Since(startedAt) < healthyAfter {
					fastFails++
				} else {
					fastFails = 0 // ran long enough to be healthy; reset
				}
				if fastFails >= maxFastFails {
					log.Fatalf("supervisor: bridge failed %d times in a row (last: %v); "+
						"giving up — check config (e.g. run via 'make bridge-dev' so "+
						"AGENT_BRIDGE_TOKEN is exported)", fastFails, err)
				}
				backoff := baseBackoff
				if fastFails > 0 {
					backoff = baseBackoff << (fastFails - 1)
					if backoff > maxBackoff {
						backoff = maxBackoff
					}
				}
				log.Printf("supervisor: bridge exited (%v); restarting in %s", err, backoff)
				time.Sleep(backoff)
				break inner
			case <-tick.C:
				if changed(base, mtimes(watch)) {
					log.Println("supervisor: change detected, reloading bridge")
					tick.Stop()
					terminate(proc)
					<-done
					fastFails = 0 // intentional reload, not a failure
					time.Sleep(300 * time.Millisecond) // let the port free
					break inner
				}
			}
		}
	}
}

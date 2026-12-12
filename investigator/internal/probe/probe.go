// Package probe wires a single-concern investigation function onto the bus (ADR-0004).
package probe

import (
	"encoding/json"
	"log"

	"github.com/nats-io/nats.go"

	"provengo/investigator/internal/bus"
	"provengo/investigator/internal/facts"
)

// Fn inspects a project (read-only) and returns the data for one fact kind.
type Fn func(p facts.Project) map[string]any

// Register subscribes a probe to discovered/refresh and publishes its fact.
func Register(nc *nats.Conn, kind string, fn Fn) error {
	handler := func(m *nats.Msg) {
		var p facts.Project
		if json.Unmarshal(m.Data, &p) != nil || p.Path == "" {
			return
		}
		data := fn(p)
		b, err := json.Marshal(facts.New(p, kind, "probe-"+kind, data))
		if err != nil {
			return
		}
		if err := nc.Publish(bus.SubjFactPrefix+kind, b); err != nil {
			log.Printf("probe %s publish: %v", kind, err)
		}
	}
	if _, err := nc.Subscribe(bus.SubjDiscovered, handler); err != nil {
		return err
	}
	_, err := nc.Subscribe(bus.SubjRefresh, handler)
	return err
}

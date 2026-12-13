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
	// Queue-subscribe so that if more than one investigatord is alive (e.g. a stale
	// copy left behind by a reload), each project event is handled by exactly one
	// probe of this kind — not once per instance. Prevents duplicate-fact storms.
	queue := "probe." + kind
	if _, err := nc.QueueSubscribe(bus.SubjDiscovered, queue, handler); err != nil {
		return err
	}
	_, err := nc.QueueSubscribe(bus.SubjRefresh, queue, handler)
	return err
}

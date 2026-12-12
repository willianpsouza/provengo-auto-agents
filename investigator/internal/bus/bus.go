// Package bus holds NATS subjects and the connection helper (ADR-0004).
package bus

import (
	"os"

	"github.com/nats-io/nats.go"
)

const (
	SubjDiscovered = "paa.project.discovered" // mapper -> probes
	SubjRefresh    = "paa.project.refresh"    // mapper tick -> probes
	SubjFactPrefix = "paa.project.fact."      // probes -> sink (+ <kind>)
	SubjFactAll    = "paa.project.fact.*"     // sink subscription
)

// URL is the NATS endpoint (host-mapped; 4232 avoids provengopay's 4222).
func URL() string {
	if v := os.Getenv("NATS_URL"); v != "" {
		return v
	}
	return "nats://127.0.0.1:4232"
}

// Connect opens a resilient connection that reconnects forever.
func Connect(name string) (*nats.Conn, error) {
	return nats.Connect(URL(),
		nats.Name(name),
		nats.MaxReconnects(-1),
		nats.ReconnectWait(nats.DefaultReconnectWait),
	)
}

// Package facts defines the messages exchanged on the bus (ADR-0004).
package facts

import "time"

// Project is the unit of investigation: a directory under the projects root.
type Project struct {
	Name string `json:"name"`
	Path string `json:"path"`
}

// Fact is one probe's structured observation about a project.
type Fact struct {
	Project string         `json:"project"`
	Path    string         `json:"path"`
	Kind    string         `json:"kind"`
	Data    map[string]any `json:"data"`
	TS      string         `json:"ts"`
	Source  string         `json:"source"`
}

func New(p Project, kind, source string, data map[string]any) Fact {
	return Fact{
		Project: p.Name, Path: p.Path, Kind: kind, Data: data,
		TS: time.Now().UTC().Format(time.RFC3339), Source: source,
	}
}

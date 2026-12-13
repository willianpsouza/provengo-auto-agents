// Package scan does read-only host inspection of a project directory (ADR-0004).
// Never mutates anything; never starts/stops containers; honors "don't touch unrelated hosts".
package scan

import (
	"bufio"
	"context"
	"encoding/json"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
)

var composeFiles = []string{"docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"}

func exists(root, name string) bool {
	_, err := os.Stat(filepath.Join(root, name))
	return err == nil
}

func run(ctx context.Context, dir, name string, args ...string) (string, error) {
	cmd := exec.CommandContext(ctx, name, args...)
	cmd.Dir = dir
	out, err := cmd.Output()
	return string(out), err
}

// ---- technologies -------------------------------------------------------------------

var techKeywords = map[string]string{
	"postgres": "postgres", "postgresql": "postgres", "timescale": "postgres",
	"pgbouncer": "pgbouncer", "mysql": "mysql", "mariadb": "mariadb", "mongo": "mongodb",
	"redis": "redis", "valkey": "redis", "memcached": "memcached",
	"nginx": "nginx", "caddy": "caddy", "traefik": "traefik", "haproxy": "haproxy",
	"envoy": "envoy", "rabbitmq": "rabbitmq", "kafka": "kafka", "nats": "nats",
	"elasticsearch": "elasticsearch", "opensearch": "opensearch", "clickhouse": "clickhouse",
	"scylla": "scylladb", "cassandra": "cassandra", "minio": "minio", "ollama": "ollama",
	"prometheus": "prometheus", "grafana": "grafana", "keycloak": "keycloak",
}

// projectDir is a discovered directory that may hold a manifest (the root, or a bounded subproject).
type projectDir struct{ abs, rel string }

// projectDirs returns the root plus bounded (depth<=2) subdirectories, skipping vendored/hidden
// trees, so probes see monorepo subprojects (backend/, frontend/, services/*) and not just the root.
func projectDirs(root string) []projectDir {
	dirs := []projectDir{{abs: root, rel: "."}}
	const maxDepth = 2
	count := 0
	_ = filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil || !d.IsDir() || path == root {
			return nil
		}
		name := d.Name()
		if skipDirs[name] || strings.HasPrefix(name, ".") {
			return filepath.SkipDir
		}
		rel, _ := filepath.Rel(root, path)
		if len(strings.Split(rel, string(os.PathSeparator))) > maxDepth {
			return filepath.SkipDir
		}
		count++
		if count > 400 {
			return filepath.SkipAll
		}
		dirs = append(dirs, projectDir{abs: path, rel: rel})
		return nil
	})
	return dirs
}

func langsInDir(dir string, set map[string]bool) {
	if exists(dir, "go.mod") {
		set["go"] = true
	}
	if exists(dir, "package.json") {
		set["node"] = true
	}
	if exists(dir, "pyproject.toml") || exists(dir, "requirements.txt") {
		set["python"] = true
	}
	if exists(dir, "Cargo.toml") {
		set["rust"] = true
	}
	if exists(dir, "pom.xml") || exists(dir, "build.gradle") {
		set["java"] = true
	}
	if exists(dir, "pubspec.yaml") {
		set["dart"] = true
	}
}

// parsePubspec reads dependency names from a Dart/Flutter pubspec.yaml (dependencies +
// dev_dependencies), skipping the flutter/flutter_test SDK pseudo-entries. Indent-based, no YAML dep.
func parsePubspec(b []byte) []string {
	var out []string
	inDeps := false
	for _, raw := range strings.Split(string(b), "\n") {
		line := strings.TrimRight(raw, "\r")
		trimmed := strings.TrimLeft(line, " ")
		if trimmed == "" || strings.HasPrefix(trimmed, "#") {
			continue
		}
		if indent := len(line) - len(trimmed); indent == 0 {
			key := strings.TrimSpace(strings.SplitN(line, ":", 2)[0])
			inDeps = key == "dependencies" || key == "dev_dependencies"
		} else if inDeps && indent == 2 {
			name := strings.TrimSpace(strings.SplitN(trimmed, ":", 2)[0])
			if name != "" && name != "flutter" && name != "flutter_test" {
				out = append(out, name)
			}
		}
	}
	return out
}

func Techs(root string) []string {
	set := map[string]bool{}
	for _, pd := range projectDirs(root) {
		langsInDir(pd.abs, set)
		for _, c := range composeFiles {
			if b, err := os.ReadFile(filepath.Join(pd.abs, c)); err == nil {
				set["docker"] = true
				text := strings.ToLower(string(b))
				for kw, tech := range techKeywords {
					if strings.Contains(text, kw) {
						set[tech] = true
					}
				}
			}
		}
		if exists(pd.abs, "Dockerfile") {
			set["docker"] = true
		}
	}
	return sortedKeys(set)
}

// ---- runtime (docker compose ps, read-only) -----------------------------------------

type Service struct {
	Name   string `json:"name"`
	State  string `json:"state"`
	Status string `json:"status"`
	Image  string `json:"image"`
}

func hasCompose(root string) bool {
	for _, c := range composeFiles {
		if exists(root, c) {
			return true
		}
	}
	return false
}

func Runtime(root string) (running bool, services []Service, dockerAvailable bool) {
	if _, err := exec.LookPath("docker"); err != nil {
		return false, nil, false
	}
	dockerAvailable = true
	if !hasCompose(root) {
		return false, nil, true
	}
	ctx, cancel := context.WithTimeout(context.Background(), 12*time.Second)
	defer cancel()
	out, err := run(ctx, root, "docker", "compose", "ps", "--all", "--format", "json")
	if err != nil {
		return false, nil, true
	}
	out = strings.TrimSpace(out)
	var rows []map[string]any
	if strings.HasPrefix(out, "[") {
		_ = json.Unmarshal([]byte(out), &rows)
	} else {
		for _, line := range strings.Split(out, "\n") {
			line = strings.TrimSpace(line)
			if line == "" {
				continue
			}
			var r map[string]any
			if json.Unmarshal([]byte(line), &r) == nil {
				rows = append(rows, r)
			}
		}
	}
	for _, r := range rows {
		s := Service{
			Name:   str(r["Service"], str(r["Name"], "")),
			State:  strings.ToLower(str(r["State"], "")),
			Status: str(r["Status"], ""),
			Image:  str(r["Image"], ""),
		}
		if s.State == "running" {
			running = true
		}
		services = append(services, s)
	}
	return running, services, true
}

// ---- README -------------------------------------------------------------------------

func Readme(root string, limit int) string {
	for _, fn := range []string{"README.md", "README.MD", "Readme.md", "readme.md", "README", "README.txt"} {
		fp := filepath.Join(root, fn)
		f, err := os.Open(fp)
		if err != nil {
			continue
		}
		defer f.Close()
		var out []string
		total := 0
		sc := bufio.NewScanner(f)
		sc.Buffer(make([]byte, 1024*1024), 1024*1024)
		for sc.Scan() {
			s := strings.TrimSpace(sc.Text())
			if s == "" || strings.HasPrefix(s, "#") || strings.HasPrefix(s, "![") ||
				strings.HasPrefix(s, "[!") || strings.HasPrefix(s, "---") ||
				strings.HasPrefix(s, "===") || strings.HasPrefix(s, "<") ||
				strings.HasPrefix(s, "|") || strings.HasPrefix(s, "```") ||
				strings.HasPrefix(s, "> ") || strings.HasPrefix(s, "- [") {
				continue
			}
			out = append(out, s)
			total += len(s)
			if total > limit {
				break
			}
		}
		joined := strings.Join(out, " ")
		if len(joined) > limit {
			joined = joined[:limit]
		}
		return joined
	}
	return ""
}

// ---- libraries ----------------------------------------------------------------------

var (
	goRequire = regexp.MustCompile(`^\s*([\w./-]+)\s+v[\w.\-+]+`)
	reqSplit  = regexp.MustCompile(`[=<>!~\[ ;]`)
	pyMainDep = regexp.MustCompile(`\bdependencies\s*=\s*\[`)
	pyArrayAt = regexp.MustCompile(`=\s*\[`)
	pyQuoted  = regexp.MustCompile(`"([^"]+)"|'([^']+)'`)
)

// matchBracket returns the content between the '[' at index open and its matching ']' (depth-aware,
// quote-aware so brackets inside strings like "psycopg[binary,pool]" don't close the array early),
// plus the index just past the closing ']'.
func matchBracket(text string, open int) (inner string, end int) {
	depth := 0
	var inStr byte
	for i := open; i < len(text); i++ {
		c := text[i]
		if inStr != 0 {
			if c == inStr {
				inStr = 0
			}
			continue
		}
		switch c {
		case '"', '\'':
			inStr = c
		case '[':
			depth++
		case ']':
			if depth--; depth == 0 {
				return text[open+1 : i], i + 1
			}
		}
	}
	return "", len(text)
}

// parsePyproject extracts dependency names from PEP 621 [project].dependencies, every array under
// [project.optional-dependencies], and a [tool.poetry.dependencies] table. Regex-only (no TOML dep).
func parsePyproject(b []byte) []string {
	text := string(b)
	seen := map[string]bool{}
	var out []string
	add := func(raw string) {
		name := strings.TrimSpace(reqSplit.Split(strings.TrimSpace(raw), 2)[0])
		if name == "" || strings.EqualFold(name, "python") || seen[name] {
			return
		}
		seen[name] = true
		out = append(out, name)
	}
	grabQuoted := func(block string) {
		for _, q := range pyQuoted.FindAllStringSubmatch(block, -1) {
			s := q[1]
			if s == "" {
				s = q[2]
			}
			add(s)
		}
	}
	if loc := pyMainDep.FindStringIndex(text); loc != nil {
		inner, _ := matchBracket(text, loc[1]-1)
		grabQuoted(inner)
	}
	if i := strings.Index(text, "[project.optional-dependencies]"); i >= 0 {
		sec := text[i:]
		if j := strings.Index(sec[1:], "\n["); j >= 0 {
			sec = sec[:j+1]
		}
		for _, loc := range pyArrayAt.FindAllStringIndex(sec, -1) {
			inner, _ := matchBracket(sec, loc[1]-1)
			grabQuoted(inner)
		}
	}
	if i := strings.Index(text, "[tool.poetry.dependencies]"); i >= 0 {
		sec := text[i+len("[tool.poetry.dependencies]"):]
		if j := strings.Index(sec, "\n["); j >= 0 {
			sec = sec[:j]
		}
		for _, line := range strings.Split(sec, "\n") {
			line = strings.TrimSpace(line)
			if line == "" || strings.HasPrefix(line, "#") {
				continue
			}
			if eq := strings.Index(line, "="); eq > 0 {
				add(line[:eq])
			}
		}
	}
	return out
}

// libsInDir reads dependency manifests in one directory, prefixing each lib with its subpath
// when the directory is not the project root (so a monorepo's backend/ and frontend/ stay distinct).
func libsInDir(dir, rel string) []string {
	prefix := ""
	if rel != "." {
		prefix = rel + ": "
	}
	var out []string
	add := func(name string) {
		if name != "" {
			out = append(out, prefix+name)
		}
	}
	if b, err := os.ReadFile(filepath.Join(dir, "go.mod")); err == nil {
		for _, line := range strings.Split(string(b), "\n") {
			if m := goRequire.FindStringSubmatch(line); m != nil && strings.Contains(m[1], "/") {
				add(m[1])
			}
		}
	}
	if b, err := os.ReadFile(filepath.Join(dir, "package.json")); err == nil {
		var pkg struct {
			Deps map[string]string `json:"dependencies"`
			Dev  map[string]string `json:"devDependencies"`
		}
		if json.Unmarshal(b, &pkg) == nil {
			for k := range pkg.Deps {
				add(k)
			}
			for k := range pkg.Dev {
				add(k)
			}
		}
	}
	if b, err := os.ReadFile(filepath.Join(dir, "pyproject.toml")); err == nil {
		for _, name := range parsePyproject(b) {
			add(name)
		}
	} else if b, err := os.ReadFile(filepath.Join(dir, "requirements.txt")); err == nil {
		for _, line := range strings.Split(string(b), "\n") {
			line = strings.TrimSpace(line)
			if line == "" || strings.HasPrefix(line, "#") {
				continue
			}
			add(reqSplit.Split(line, 2)[0])
		}
	}
	if b, err := os.ReadFile(filepath.Join(dir, "pubspec.yaml")); err == nil {
		for _, name := range parsePubspec(b) {
			add(name)
		}
	}
	return out
}

func Libs(root string, max int) []string {
	var libs []string
	for _, pd := range projectDirs(root) {
		libs = append(libs, libsInDir(pd.abs, pd.rel)...)
	}
	sort.Strings(libs)
	if len(libs) > max {
		libs = libs[:max]
	}
	return libs
}

// ---- docker -------------------------------------------------------------------------

var fromLine = regexp.MustCompile(`(?mi)^\s*FROM\s+([^\s]+)`)

func Docker(root string) (hasDockerfile bool, images []string) {
	set := map[string]bool{}
	if b, err := os.ReadFile(filepath.Join(root, "Dockerfile")); err == nil {
		hasDockerfile = true
		for _, m := range fromLine.FindAllStringSubmatch(string(b), -1) {
			if !strings.EqualFold(m[1], "scratch") {
				set[m[1]] = true
			}
		}
	}
	for _, c := range composeFiles {
		if b, err := os.ReadFile(filepath.Join(root, c)); err == nil {
			for _, line := range strings.Split(string(b), "\n") {
				line = strings.TrimSpace(line)
				if strings.HasPrefix(line, "image:") {
					img := strings.TrimSpace(strings.TrimPrefix(line, "image:"))
					img = strings.Trim(img, `"'`)
					if img != "" {
						set[img] = true
					}
				}
			}
		}
	}
	return hasDockerfile, sortedKeys(set)
}

// ---- git / repository / visibility --------------------------------------------------

type GitInfo struct {
	IsRepo     bool   `json:"is_repo"`
	Remote     string `json:"remote"`
	Host       string `json:"host"`
	Slug       string `json:"slug"`
	Branch     string `json:"branch"`
	LastCommit string `json:"last_commit"`
	Private    *bool  `json:"private"` // nil = unknown
	Visibility string `json:"visibility"`
}

var scpLike = regexp.MustCompile(`^git@([^:]+):(.+?)(?:\.git)?$`)
var httpLike = regexp.MustCompile(`^https?://([^/]+)/(.+?)(?:\.git)?$`)

func Git(root string) GitInfo {
	g := GitInfo{}
	if _, err := exec.LookPath("git"); err != nil {
		return g
	}
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	if _, err := run(ctx, root, "git", "rev-parse", "--is-inside-work-tree"); err != nil {
		return g
	}
	g.IsRepo = true
	if out, err := run(ctx, root, "git", "rev-parse", "--abbrev-ref", "HEAD"); err == nil {
		g.Branch = strings.TrimSpace(out)
	}
	if out, err := run(ctx, root, "git", "log", "-1", "--pretty=%h %s"); err == nil {
		g.LastCommit = strings.TrimSpace(out)
	}
	if out, err := run(ctx, root, "git", "remote", "get-url", "origin"); err == nil {
		g.Remote = strings.TrimSpace(out)
		g.Host, g.Slug = parseRemote(g.Remote)
	}
	// Visibility only for a known GitHub slug, via the host's own gh auth (metadata only).
	if g.Slug != "" && strings.Contains(g.Host, "github") {
		if _, err := exec.LookPath("gh"); err == nil {
			out, err := run(ctx, root, "gh", "repo", "view", g.Slug, "--json", "visibility,isPrivate")
			if err == nil {
				var v struct {
					Visibility string `json:"visibility"`
					IsPrivate  bool   `json:"isPrivate"`
				}
				if json.Unmarshal([]byte(out), &v) == nil {
					g.Visibility = strings.ToLower(v.Visibility)
					p := v.IsPrivate
					g.Private = &p
				}
			}
		}
	}
	return g
}

func parseRemote(url string) (host, slug string) {
	if m := scpLike.FindStringSubmatch(url); m != nil {
		return m[1], m[2]
	}
	if m := httpLike.FindStringSubmatch(url); m != nil {
		return m[1], m[2]
	}
	return "", ""
}

// ---- tests + coverage (first guardian probe) ----------------------------------------

type TestsInfo struct {
	HasTests       bool     `json:"has_tests"`
	TestFiles      int      `json:"test_files"`
	Frameworks     []string `json:"frameworks"`
	CoveragePct    *float64 `json:"coverage_pct"`    // nil = no committed coverage report
	CoverageSource string   `json:"coverage_source"` // which report the number came from
}

var skipDirs = map[string]bool{
	"node_modules": true, "vendor": true, ".git": true, "dist": true, "build": true,
	".next": true, "target": true, ".venv": true, "venv": true, "__pycache__": true,
	".gocache": true, ".gopath": true,
}

// Tests detects test files and reads coverage from a COMMITTED report. It never runs tests.
func Tests(root string) TestsInfo {
	info := TestsInfo{}
	fw := map[string]bool{}
	scanned := 0
	_ = filepath.WalkDir(root, func(path string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if d.IsDir() {
			if path != root && (skipDirs[d.Name()] || strings.HasPrefix(d.Name(), ".")) {
				return filepath.SkipDir
			}
			return nil
		}
		scanned++
		if scanned > 60000 {
			return filepath.SkipAll
		}
		n := d.Name()
		switch {
		case strings.HasSuffix(n, "_test.go"):
			info.TestFiles++
			fw["go test"] = true
		case strings.HasSuffix(n, ".test.ts") || strings.HasSuffix(n, ".test.js") ||
			strings.HasSuffix(n, ".spec.ts") || strings.HasSuffix(n, ".spec.js") ||
			strings.HasSuffix(n, ".test.tsx") || strings.HasSuffix(n, ".spec.tsx"):
			info.TestFiles++
			fw["jest/vitest"] = true
		case strings.HasPrefix(n, "test_") && strings.HasSuffix(n, ".py"),
			strings.HasSuffix(n, "_test.py"):
			info.TestFiles++
			fw["pytest"] = true
		case strings.HasSuffix(n, "_test.rs"):
			info.TestFiles++
			fw["cargo test"] = true
		}
		return nil
	})
	info.HasTests = info.TestFiles > 0
	info.Frameworks = sortedKeys(fw)
	if pct, src := coverageFromReport(root); src != "" {
		info.CoveragePct = &pct
		info.CoverageSource = src
	}
	return info
}

var coberturaLineRate = regexp.MustCompile(`line-rate="([0-9.]+)"`)

// coverageFromReport reads a percentage from a committed coverage artifact (no test run).
func coverageFromReport(root string) (float64, string) {
	// Istanbul JSON summary.
	if b, err := os.ReadFile(filepath.Join(root, "coverage", "coverage-summary.json")); err == nil {
		var s struct {
			Total struct {
				Lines struct {
					Pct float64 `json:"pct"`
				} `json:"lines"`
			} `json:"total"`
		}
		if json.Unmarshal(b, &s) == nil && s.Total.Lines.Pct > 0 {
			return round1(s.Total.Lines.Pct), "istanbul"
		}
	}
	// Cobertura XML (coverage.xml): line-rate is a 0..1 fraction.
	for _, p := range []string{"coverage.xml", filepath.Join("coverage", "cobertura.xml")} {
		if b, err := os.ReadFile(filepath.Join(root, p)); err == nil {
			if m := coberturaLineRate.FindSubmatch(b); m != nil {
				if f, e := strconv.ParseFloat(string(m[1]), 64); e == nil {
					return round1(f * 100), "cobertura"
				}
			}
		}
	}
	// lcov.info: aggregate LF (lines found) / LH (lines hit).
	for _, p := range []string{"lcov.info", filepath.Join("coverage", "lcov.info")} {
		if b, err := os.ReadFile(filepath.Join(root, p)); err == nil {
			var lf, lh float64
			for _, line := range strings.Split(string(b), "\n") {
				if v, ok := strings.CutPrefix(line, "LF:"); ok {
					if f, e := strconv.ParseFloat(strings.TrimSpace(v), 64); e == nil {
						lf += f
					}
				} else if v, ok := strings.CutPrefix(line, "LH:"); ok {
					if f, e := strconv.ParseFloat(strings.TrimSpace(v), 64); e == nil {
						lh += f
					}
				}
			}
			if lf > 0 {
				return round1(lh / lf * 100), "lcov"
			}
		}
	}
	return 0, ""
}

func round1(f float64) float64 {
	return float64(int(f*10+0.5)) / 10
}

// ---- helpers ------------------------------------------------------------------------

func str(v any, def string) string {
	if s, ok := v.(string); ok && s != "" {
		return s
	}
	return def
}

func sortedKeys(m map[string]bool) []string {
	out := make([]string, 0, len(m))
	for k := range m {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

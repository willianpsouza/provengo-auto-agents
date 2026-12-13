package scan

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// writeFile creates dir tree + file for a synthetic project.
func writeFile(t *testing.T, root, rel, body string) {
	t.Helper()
	p := filepath.Join(root, rel)
	if err := os.MkdirAll(filepath.Dir(p), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(p, []byte(body), 0o644); err != nil {
		t.Fatal(err)
	}
}

func has(list []string, want string) bool {
	for _, s := range list {
		if s == want {
			return true
		}
	}
	return false
}

// A polyglot monorepo: nothing at root except pyproject; go + node live in subdirs.
func monorepo(t *testing.T) string {
	root := t.TempDir()
	writeFile(t, root, "pyproject.toml", `[project]
name = "paa"
dependencies = [
    "fastapi>=0.115.0",
    "psycopg[binary,pool]>=3.2.0",
    "nats-py>=2.7.0",
]
[project.optional-dependencies]
dev = ["pytest>=8.3.0", "ruff>=0.7.0"]
`)
	writeFile(t, root, "backend/go.mod", `module example/backend

go 1.23

require (
	github.com/go-chi/chi/v5 v5.1.0
	github.com/jmoiron/sqlx v1.4.0
)
`)
	writeFile(t, root, "frontend/package.json", `{
  "name": "web",
  "dependencies": { "next": "15.0.0", "react": "19.0.0" },
  "devDependencies": { "typescript": "5.6.0" }
}`)
	// vendored tree must be ignored
	writeFile(t, root, "frontend/node_modules/left-pad/package.json", `{"dependencies":{"junk":"1.0.0"}}`)
	return root
}

func TestTechsMonorepoSubdirs(t *testing.T) {
	root := monorepo(t)
	got := Techs(root)
	for _, want := range []string{"go", "node", "python"} {
		if !has(got, want) {
			t.Errorf("Techs missing %q; got %v", want, got)
		}
	}
}

func TestLibsMonorepoSubdirsPrefixedAndParsed(t *testing.T) {
	root := monorepo(t)
	got := Libs(root, 100)

	// pyproject (root, unprefixed) incl optional-dependencies; python itself excluded.
	for _, want := range []string{"fastapi", "psycopg", "nats-py", "pytest", "ruff"} {
		if !has(got, want) {
			t.Errorf("Libs missing root pyproject dep %q; got %v", want, got)
		}
	}
	if has(got, "python") {
		t.Errorf("Libs must not list 'python' as a dependency; got %v", got)
	}
	// go.mod (prefixed with subdir)
	for _, want := range []string{"backend: github.com/go-chi/chi/v5", "backend: github.com/jmoiron/sqlx"} {
		if !has(got, want) {
			t.Errorf("Libs missing prefixed go dep %q; got %v", want, got)
		}
	}
	// package.json deps + devDeps (prefixed)
	for _, want := range []string{"frontend: next", "frontend: react", "frontend: typescript"} {
		if !has(got, want) {
			t.Errorf("Libs missing prefixed node dep %q; got %v", want, got)
		}
	}
	// node_modules must be skipped
	for _, s := range got {
		if strings.Contains(s, "node_modules") || strings.Contains(s, "junk") {
			t.Errorf("Libs leaked vendored dep: %q", s)
		}
	}
}

func TestDartPubspec(t *testing.T) {
	root := t.TempDir()
	writeFile(t, root, "pubspec.yaml", `name: myapp
dependencies:
  flutter:
    sdk: flutter
  http: ^1.2.0
  provider: ^6.1.0
dev_dependencies:
  flutter_test:
    sdk: flutter
  mockito: ^5.4.0
`)
	if !has(Techs(root), "dart") {
		t.Errorf("Techs should detect dart; got %v", Techs(root))
	}
	got := Libs(root, 100)
	for _, want := range []string{"http", "provider", "mockito"} {
		if !has(got, want) {
			t.Errorf("Libs missing pubspec dep %q; got %v", want, got)
		}
	}
	for _, bad := range []string{"flutter", "flutter_test"} {
		if has(got, bad) {
			t.Errorf("Libs must skip SDK pseudo-dep %q; got %v", bad, got)
		}
	}
}

func TestParsePyprojectPoetry(t *testing.T) {
	got := parsePyproject([]byte(`[tool.poetry.dependencies]
python = "^3.12"
django = "^5.0"
celery = { version = "^5.3", extras = ["redis"] }
`))
	if !has(got, "django") || !has(got, "celery") {
		t.Errorf("poetry deps missing; got %v", got)
	}
	if has(got, "python") {
		t.Errorf("poetry must not list 'python'; got %v", got)
	}
}

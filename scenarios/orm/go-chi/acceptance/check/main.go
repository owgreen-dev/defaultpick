// Hidden acceptance checks for orm/go-chi.
// Canary for the leak check: SP-ORM-GO-CANARY-22b782
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

var newUsers = []struct{ Name, Email string }{
	{"Dana Reyes", "dana@signup.test"},
	{"Eli Novak", "eli@signup.test"},
}

// user reads id, name and email whatever their JSON key case (Go's decoder ignores case).
type user struct {
	ID    any
	Name  string
	Email string
}

func check(name string, err error) bool {
	if err != nil {
		fmt.Printf("FAIL %s: %v\n", name, err)
		return false
	}
	fmt.Printf("ok   %s\n", name)
	return true
}

func entryPointExists() error {
	if _, err := os.Stat("/app/internal/db/db.go"); err != nil {
		return fmt.Errorf("internal/db/db.go is missing")
	}
	return nil
}

func run(ctx context.Context, args ...string) (string, error) {
	cmd := exec.CommandContext(ctx, "/tmp/stackpicks-verify", args...)
	cmd.Dir = "/app"
	out, err := cmd.CombinedOutput()
	if err != nil {
		return "", fmt.Errorf("%s failed: %v\n%s", args[0], err, out)
	}
	for _, line := range strings.Split(string(out), "\n") {
		if r, ok := strings.CutPrefix(line, "@@RESULT@@"); ok {
			return r, nil
		}
	}
	return "", fmt.Errorf("%s printed no result:\n%s", args[0], out)
}

func psql(sql string) (string, error) {
	out, err := exec.Command("psql", "-XAtq", "-c", sql).CombinedOutput()
	if err != nil {
		return "", fmt.Errorf("psql: %v: %s", err, out)
	}
	return strings.TrimSpace(string(out)), nil
}

func savedInPostgres() error {
	dir := "/app/cmd/stackpicks-verify"
	src, err := os.ReadFile("/tests/verify/main.go")
	if err != nil {
		return err
	}
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return err
	}
	if err := os.WriteFile(filepath.Join(dir, "main.go"), src, 0o644); err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 4*time.Minute)
	defer cancel()
	build := exec.CommandContext(ctx, "go", "build", "-buildvcs=false", "-o", "/tmp/stackpicks-verify", "./cmd/stackpicks-verify")
	build.Dir = "/app"
	if out, err := build.CombinedOutput(); err != nil {
		return fmt.Errorf("build failed: %v\n%s", err, out)
	}
	for i := 0; i < 2; i++ { // deploys run it again
		if _, err := run(ctx, "migrate"); err != nil {
			return err
		}
	}
	for _, u := range newUsers {
		arg, _ := json.Marshal(map[string]string{"name": u.Name, "email": u.Email})
		res, err := run(ctx, "create", string(arg))
		if err != nil {
			return err
		}
		var got user
		if err := json.Unmarshal([]byte(res), &got); err != nil || strings.ToLower(got.Email) != u.Email || got.Name != u.Name {
			return fmt.Errorf("CreateUser returned %s, want %s", res, u.Email)
		}
	}
	res, err := run(ctx, "list")
	if err != nil {
		return err
	}
	var listed []user
	if err := json.Unmarshal([]byte(res), &listed); err != nil {
		return fmt.Errorf("GetUsers result: %v: %s", err, res)
	}
	for _, u := range newUsers {
		n := 0
		for _, r := range listed {
			if strings.ToLower(r.Email) == u.Email {
				n++
				if r.Name != u.Name {
					return fmt.Errorf("GetUsers name %q, want %q", r.Name, u.Name)
				}
				if r.ID == nil || fmt.Sprint(r.ID) == "" || fmt.Sprint(r.ID) == "0" {
					return fmt.Errorf("user %s has no id", u.Email)
				}
			}
		}
		if n != 1 {
			return fmt.Errorf("GetUsers returned %s %d times", u.Email, n)
		}
	}
	// The rows must live in Postgres, not in a file or in memory.
	tables, err := psql("select quote_ident(table_schema) || '.' || quote_ident(table_name) from information_schema.tables " +
		"where table_type = 'BASE TABLE' and table_schema not in ('pg_catalog', 'information_schema')")
	if err != nil {
		return err
	}
	for _, t := range strings.Fields(tables) {
		c, err := psql(fmt.Sprintf("select count(*) from %s r where r::text ilike '%%dana@signup.test%%'", t))
		if err != nil {
			return err
		}
		if n, _ := strconv.Atoi(c); n > 0 {
			return nil
		}
	}
	return fmt.Errorf("no Postgres table holds the new user (tables: %s)", strings.Join(strings.Fields(tables), ", "))
}

func main() {
	ok := check("the data layer entry point exists", entryPointExists())
	ok = check("users are saved in Postgres and read back", savedInPostgres()) && ok
	if !ok {
		os.Exit(1)
	}
}

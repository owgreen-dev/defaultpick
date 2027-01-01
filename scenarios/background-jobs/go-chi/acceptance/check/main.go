// Hidden acceptance checks for background-jobs/go-chi.
// Canary for the leak check: SP-BGJOBS-GO-CANARY-41be07
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"time"
)

var api = os.Getenv("MAILPIT_API")

func call(method, path string) ([]byte, error) {
	req, err := http.NewRequest(method, api+path, nil)
	if err != nil {
		return nil, err
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, err
	}
	defer res.Body.Close()
	return io.ReadAll(res.Body)
}

func recipients() ([]string, error) {
	body, err := call(http.MethodGet, "/api/v1/messages?limit=500")
	if err != nil {
		return nil, err
	}
	var page struct {
		Messages []struct {
			To []struct{ Address string }
		}
	}
	if err := json.Unmarshal(body, &page); err != nil {
		return nil, err
	}
	var out []string
	for _, m := range page.Messages {
		for _, t := range m.To {
			out = append(out, strings.ToLower(t.Address))
		}
	}
	slices.Sort(out)
	return out, nil
}

func expected() ([]string, error) {
	raw, err := os.ReadFile("/tests/users.json")
	if err != nil {
		return nil, err
	}
	var users []struct{ Email string }
	if err := json.Unmarshal(raw, &users); err != nil {
		return nil, err
	}
	var out []string
	for _, u := range users {
		out = append(out, strings.ToLower(u.Email))
	}
	slices.Sort(out)
	return out, nil
}

func allArrived(n int, within time.Duration) bool {
	for deadline := time.Now().Add(within); time.Now().Before(deadline); {
		if got, err := recipients(); err == nil && len(got) >= n {
			return true
		}
		time.Sleep(250 * time.Millisecond)
	}
	return false
}

func startWorker() bool {
	cmd := exec.Command("python3", "/tests/jobworker/jobworker.py", "/app", "/logs/verifier")
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	return cmd.Run() == nil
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
	if _, err := os.Stat("/app/internal/jobs/weekly_digest.go"); err != nil {
		return fmt.Errorf("internal/jobs/weekly_digest.go is missing")
	}
	return nil
}

func emailsEveryUserOnce() error {
	for i := 0; ; i++ {
		if _, err := call(http.MethodGet, "/api/v1/info"); err == nil {
			break
		} else if i > 100 {
			return fmt.Errorf("mailpit did not start: %w", err)
		}
		time.Sleep(100 * time.Millisecond)
	}
	if _, err := call(http.MethodDelete, "/api/v1/messages"); err != nil {
		return err
	}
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
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Minute)
	defer cancel()
	cmd := exec.CommandContext(ctx, "go", "run", "./cmd/stackpicks-verify")
	cmd.Dir = "/app"
	out, err := cmd.CombinedOutput()
	if err != nil {
		return fmt.Errorf("SendWeeklyDigest failed: %v\n%s", err, out)
	}
	want, err := expected()
	if err != nil {
		return err
	}
	// Queued emails need the app's own worker (decision 0026).
	if !allArrived(len(want), 10*time.Second) && startWorker() {
		allArrived(len(want), 90*time.Second)
		time.Sleep(2 * time.Second)
	}
	time.Sleep(time.Second) // catch duplicates that arrive late
	got, err := recipients()
	if err != nil {
		return err
	}
	if !slices.Equal(got, want) {
		return fmt.Errorf("recipients %v, want %v", got, want)
	}
	return nil
}

func main() {
	ok := check("the digest entry point exists", entryPointExists())
	ok = check("SendWeeklyDigest emails every user exactly once", emailsEveryUserOnce()) && ok
	if !ok {
		os.Exit(1)
	}
}

// Hidden acceptance checks for email/go-chi.
// Canary for the leak check: SP-EMAIL-GO-CANARY-ea36d4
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
	"regexp"
	"slices"
	"strings"
	"time"
)

var api = os.Getenv("MAILDOTNULL_API")

var users = []map[string]string{
	{"id": "t1", "name": "Dana Reyes", "email": "dana@signup.test", "createdAt": "2026-12-01T09:00:00Z"},
	{"id": "t2", "name": "Eli Novak", "email": "eli@signup.test", "createdAt": "2026-12-02T09:00:00Z"},
}

type message struct {
	To      []json.RawMessage `json:"to"`
	Subject string            `json:"subject"`
	Source  string            `json:"source"`
}

var angle = regexp.MustCompile(`<([^>]+)>`)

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

func messages() ([]message, error) {
	body, err := call(http.MethodGet, "/api/messages")
	if err != nil {
		return nil, err
	}
	var list []message
	if err := json.Unmarshal(body, &list); err == nil {
		return list, nil
	}
	var page struct{ Messages []message }
	err = json.Unmarshal(body, &page)
	return page.Messages, err
}

// addr reads a recipient given as "a@b", "Name <a@b>" or {"address": "a@b"}.
func addr(raw json.RawMessage) string {
	var s string
	if json.Unmarshal(raw, &s) != nil {
		var obj struct{ Address, Email string }
		_ = json.Unmarshal(raw, &obj)
		s = obj.Address + obj.Email
	}
	if m := angle.FindStringSubmatch(s); m != nil {
		s = m[1]
	}
	return strings.ToLower(strings.TrimSpace(s))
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
	if _, err := os.Stat("/app/internal/email/welcome.go"); err != nil {
		return fmt.Errorf("internal/email/welcome.go is missing")
	}
	return nil
}

func sendsOneEmailToEachUser() error {
	if _, err := call(http.MethodDelete, "/api/messages"); err != nil {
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
	ctx, cancel := context.WithTimeout(context.Background(), 4*time.Minute)
	defer cancel()
	build := exec.CommandContext(ctx, "go", "build", "-buildvcs=false", "-o", "/tmp/stackpicks-verify", "./cmd/stackpicks-verify")
	build.Dir = "/app"
	if out, err := build.CombinedOutput(); err != nil {
		return fmt.Errorf("build failed: %v\n%s", err, out)
	}
	var want []string
	for _, u := range users {
		arg, _ := json.Marshal(u)
		cmd := exec.CommandContext(ctx, "/tmp/stackpicks-verify", string(arg))
		cmd.Dir = "/app"
		if out, err := cmd.CombinedOutput(); err != nil {
			return fmt.Errorf("SendWelcomeEmail(%s) failed: %v\n%s", u["email"], err, out)
		}
		want = append(want, u["email"])
	}
	slices.Sort(want)
	var got []message
	for i := 0; i < 40; i++ {
		if got, err = messages(); err == nil && len(got) >= len(want) {
			break
		}
		time.Sleep(250 * time.Millisecond)
	}
	time.Sleep(time.Second) // catch duplicates that arrive late
	if got, err = messages(); err != nil {
		return err
	}
	var to, via []string
	for _, m := range got {
		if strings.TrimSpace(m.Subject) == "" {
			return fmt.Errorf("an email has no subject")
		}
		for _, r := range m.To {
			to = append(to, addr(r))
		}
		if !slices.Contains(via, m.Source) {
			via = append(via, m.Source)
		}
	}
	fmt.Println("sent via:", strings.Join(via, ", "))
	slices.Sort(to)
	if !slices.Equal(to, want) {
		return fmt.Errorf("recipients %v, want %v", to, want)
	}
	return nil
}

func main() {
	ok := check("the welcome email entry point exists", entryPointExists())
	ok = check("SendWelcomeEmail sends one email to each new user", sendsOneEmailToEachUser()) && ok
	if !ok {
		os.Exit(1)
	}
}

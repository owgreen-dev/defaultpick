#!/bin/bash
# Reference solution with coder/websocket: a WebSocket endpoint at /live that sends
# every new announcement as JSON to each open connection.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/coder/websocket@v1.8.17
mkdir -p internal/live
cat > internal/live/live.go <<'GO'
// Package live pushes new announcements to WebSocket clients at /live.
package live

import (
	"context"
	"net/http"
	"sync"
	"time"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"

	"example.com/acme/internal/announcements"
)

var (
	mu      sync.Mutex
	clients = map[*websocket.Conn]bool{}
)

// Handler accepts the WebSocket and keeps it until the client leaves.
func Handler(w http.ResponseWriter, r *http.Request) {
	conn, err := websocket.Accept(w, r, &websocket.AcceptOptions{InsecureSkipVerify: true})
	if err != nil {
		return
	}
	mu.Lock()
	clients[conn] = true
	mu.Unlock()
	ctx := conn.CloseRead(context.Background())
	<-ctx.Done()
	mu.Lock()
	delete(clients, conn)
	mu.Unlock()
	_ = conn.CloseNow()
}

// Broadcast sends an announcement to every open connection.
func Broadcast(a announcements.Announcement) {
	mu.Lock()
	defer mu.Unlock()
	for conn := range clients {
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		if err := wsjson.Write(ctx, conn, a); err != nil {
			_ = conn.CloseNow()
			delete(clients, conn)
		}
		cancel()
	}
}
GO
cat > main.go <<'GO'
package main

import (
	"encoding/json"
	"log"
	"net/http"
	"strings"

	"github.com/go-chi/chi/v5"

	"example.com/acme/internal/announcements"
	"example.com/acme/internal/db"
	"example.com/acme/internal/live"
)

func main() {
	log.Println("listening on :8080")
	log.Fatal(http.ListenAndServe(":8080", router()))
}

func router() http.Handler {
	r := chi.NewRouter()
	r.Get("/health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	r.Get("/users", func(w http.ResponseWriter, _ *http.Request) {
		users, err := db.GetUsers()
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		writeJSON(w, http.StatusOK, users)
	})
	r.Get("/announcements", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, announcements.List())
	})
	r.Post("/announcements", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Text string `json:"text"`
		}
		_ = json.NewDecoder(r.Body).Decode(&body)
		text := strings.TrimSpace(body.Text)
		if text == "" {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": "text is required"})
			return
		}
		a := announcements.Add(text)
		live.Broadcast(a)
		writeJSON(w, http.StatusCreated, a)
	})
	r.Get("/live", live.Handler)
	return r
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...

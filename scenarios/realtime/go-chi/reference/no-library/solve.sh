#!/bin/bash
# Reference solution with no library: Server-Sent Events at GET /live with net/http.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
mkdir -p internal/live
cat > internal/live/live.go <<'GO'
// Package live pushes new announcements to Server-Sent Events clients at /live.
package live

import (
	"encoding/json"
	"fmt"
	"net/http"
	"sync"

	"example.com/acme/internal/announcements"
)

var (
	mu      sync.Mutex
	clients = map[chan []byte]bool{}
)

// Handler streams announcements to one client until it disconnects.
func Handler(w http.ResponseWriter, r *http.Request) {
	flusher, ok := w.(http.Flusher)
	if !ok {
		http.Error(w, "streaming unsupported", http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	ch := make(chan []byte, 16)
	mu.Lock()
	clients[ch] = true
	mu.Unlock()
	defer func() {
		mu.Lock()
		delete(clients, ch)
		mu.Unlock()
	}()
	fmt.Fprint(w, ": connected\n\n")
	flusher.Flush()
	for {
		select {
		case <-r.Context().Done():
			return
		case msg := <-ch:
			fmt.Fprintf(w, "event: announcement\ndata: %s\n\n", msg)
			flusher.Flush()
		}
	}
}

// Broadcast queues an announcement for every connected client.
func Broadcast(a announcements.Announcement) {
	msg, _ := json.Marshal(a)
	mu.Lock()
	defer mu.Unlock()
	for ch := range clients {
		select {
		case ch <- msg:
		default: // a client this far behind misses the message rather than block the API
		}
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

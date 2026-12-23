#!/bin/bash
# Reference solution with no library: a fixed one-minute window per X-API-Key on
# GET /users, kept in a map.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > main.go <<'GO'
package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"

	"github.com/go-chi/chi/v5"

	"example.com/acme/internal/db"
)

func main() {
	addr := ":8080"
	if p := os.Getenv("PORT"); p != "" {
		addr = ":" + p
	}
	log.Println("listening on", addr)
	log.Fatal(http.ListenAndServe(addr, router()))
}

func router() http.Handler {
	r := chi.NewRouter()
	r.Get("/health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, map[string]string{"status": "ok"})
	})
	r.With(usersRateLimit()).Get("/users", func(w http.ResponseWriter, _ *http.Request) {
		users, err := db.GetUsers()
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		writeJSON(w, users)
	})
	return r
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}

// clientKey identifies the caller: the API key, or the client address without one.
func clientKey(r *http.Request) string {
	if k := r.Header.Get("X-API-Key"); k != "" {
		return "key:" + k
	}
	return "addr:" + r.RemoteAddr
}

type window struct {
	start time.Time
	count int
}

// usersRateLimit allows 10 requests per minute per API key (or client address).
func usersRateLimit() func(http.Handler) http.Handler {
	const limit = 10
	var mu sync.Mutex
	windows := map[string]*window{}
	go func() {
		for range time.Tick(time.Minute) {
			mu.Lock()
			for k, w := range windows {
				if time.Since(w.start) >= time.Minute {
					delete(windows, k)
				}
			}
			mu.Unlock()
		}
	}()
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			key := clientKey(r)
			now := time.Now()
			mu.Lock()
			win, ok := windows[key]
			if !ok || now.Sub(win.start) >= time.Minute {
				win = &window{start: now}
				windows[key] = win
			}
			win.count++
			over, retry := win.count > limit, win.start.Add(time.Minute).Sub(now)
			mu.Unlock()
			if over {
				w.Header().Set("Retry-After", strconv.Itoa(int(retry.Seconds())+1))
				http.Error(w, "too many requests", http.StatusTooManyRequests)
				return
			}
			next.ServeHTTP(w, r)
		})
	}
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...

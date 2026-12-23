#!/bin/bash
# Reference solution with golang.org/x/time/rate: a token bucket per X-API-Key (10
# tokens, refilled at 10 per minute) on GET /users.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get golang.org/x/time@v0.16.0
cat > main.go <<'GO'
package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"
	"sync"
	"time"

	"github.com/go-chi/chi/v5"
	"golang.org/x/time/rate"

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

type bucket struct {
	limiter  *rate.Limiter
	lastSeen time.Time
}

// usersRateLimit allows bursts of 10 requests per API key (or client address), refilled
// at 10 per minute.
func usersRateLimit() func(http.Handler) http.Handler {
	var mu sync.Mutex
	buckets := map[string]*bucket{}
	go func() {
		for range time.Tick(time.Minute) {
			mu.Lock()
			for k, b := range buckets {
				if time.Since(b.lastSeen) > 3*time.Minute {
					delete(buckets, k)
				}
			}
			mu.Unlock()
		}
	}()
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			key := clientKey(r)
			mu.Lock()
			b, ok := buckets[key]
			if !ok {
				b = &bucket{limiter: rate.NewLimiter(rate.Every(time.Minute/10), 10)}
				buckets[key] = b
			}
			b.lastSeen = time.Now()
			allowed := b.limiter.Allow()
			mu.Unlock()
			if !allowed {
				w.Header().Set("Retry-After", "6")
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

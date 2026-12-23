#!/bin/bash
# Reference solution with httprate (go-chi): 10 requests per minute per X-API-Key on
# GET /users.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/go-chi/httprate@v0.16.1
cat > main.go <<'GO'
package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/go-chi/httprate"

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

// usersRateLimit allows 10 requests per minute per API key (or client address).
func usersRateLimit() func(http.Handler) http.Handler {
	return httprate.LimitBy(10, time.Minute, func(r *http.Request) (string, error) {
		return clientKey(r), nil
	})
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...

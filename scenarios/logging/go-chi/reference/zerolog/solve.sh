#!/bin/bash
# Reference solution with zerolog: JSON lines on stdout, a per-request logger carrying
# the request ID, one access line per request.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/rs/zerolog@v1.35.1
cat > main.go <<'GO'
package main

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"net/http"
	"os"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/go-chi/chi/v5/middleware"
	"github.com/rs/zerolog"

	"example.com/acme/internal/db"
	"example.com/acme/internal/reports"
)

var logger = zerolog.New(os.Stdout).With().Timestamp().Logger()

func main() {
	logger.Info().Str("addr", ":8080").Msg("listening")
	if err := http.ListenAndServe(":8080", router()); err != nil {
		logger.Fatal().Err(err).Msg("server stopped")
	}
}

// accessLog gives each request a logger with its request ID and writes one line when
// the request is done.
func accessLog(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := requestID(r)
		w.Header().Set("X-Request-ID", id)
		l := logger.With().Str("request_id", id).Logger()
		ww := middleware.NewWrapResponseWriter(w, r.ProtoMajor)
		start := time.Now()
		next.ServeHTTP(ww, r.WithContext(l.WithContext(r.Context())))
		l.Info().
			Str("method", r.Method).
			Str("path", r.URL.Path).
			Int("status", ww.Status()).
			Float64("duration_ms", float64(time.Since(start).Microseconds())/1000).
			Msg("request")
	})
}

func router() http.Handler {
	r := chi.NewRouter()
	r.Use(accessLog)
	r.Get("/health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, map[string]string{"status": "ok"})
	})
	r.Get("/users", func(w http.ResponseWriter, _ *http.Request) {
		users, err := db.GetUsers()
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		writeJSON(w, users)
	})
	r.Get("/reports/daily", func(w http.ResponseWriter, r *http.Request) {
		report, err := reports.Daily()
		if err != nil {
			zerolog.Ctx(r.Context()).Error().Err(err).Msg("daily report failed")
			http.Error(w, "internal error", http.StatusInternalServerError)
			return
		}
		writeJSON(w, report)
	})
	return r
}

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}

// requestID returns the caller's X-Request-ID, or a new random one.
func requestID(r *http.Request) string {
	if id := r.Header.Get("X-Request-ID"); id != "" {
		return id
	}
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...

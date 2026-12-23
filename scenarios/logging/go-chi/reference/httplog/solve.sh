#!/bin/bash
# Reference solution with httplog (go-chi, on log/slog): JSON access lines in the ECS
# schema, the request ID and any error attached to the request's line.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/go-chi/httplog/v3@v3.5.0
cat > main.go <<'GO'
package main

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"log/slog"
	"net/http"
	"os"

	"github.com/go-chi/chi/v5"
	"github.com/go-chi/httplog/v3"

	"example.com/acme/internal/db"
	"example.com/acme/internal/reports"
)

var logger = slog.New(slog.NewJSONHandler(os.Stdout, &slog.HandlerOptions{
	ReplaceAttr: httplog.SchemaECS.ReplaceAttr,
}))

func main() {
	logger.Info("listening", slog.String("addr", ":8080"))
	if err := http.ListenAndServe(":8080", router()); err != nil {
		logger.Error("server stopped", slog.Any("error", err))
		os.Exit(1)
	}
}

// withRequestID returns the request ID in X-Request-ID and adds it to the request's log line.
func withRequestID(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := requestID(r)
		w.Header().Set("X-Request-ID", id)
		httplog.SetAttrs(r.Context(), slog.String("request_id", id))
		next.ServeHTTP(w, r)
	})
}

func router() http.Handler {
	r := chi.NewRouter()
	r.Use(httplog.RequestLogger(logger, &httplog.Options{
		Level:         slog.LevelInfo,
		Schema:        httplog.SchemaECS,
		RecoverPanics: true,
	}))
	r.Use(withRequestID)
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
			// Attached to this request's access line, which carries the request ID.
			httplog.SetError(r.Context(), err)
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

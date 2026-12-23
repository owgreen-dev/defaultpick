#!/bin/bash
# Reference solution with no library: log/slog's JSON handler, a per-request logger
# carrying the request ID, one access line per request.
# Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > main.go <<'GO'
package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"log/slog"
	"net/http"
	"os"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/go-chi/chi/v5/middleware"

	"example.com/acme/internal/db"
	"example.com/acme/internal/reports"
)

var logger = slog.New(slog.NewJSONHandler(os.Stdout, nil))

type loggerKey struct{}

// logFor returns the request's logger, which carries its request ID.
func logFor(ctx context.Context) *slog.Logger {
	if l, ok := ctx.Value(loggerKey{}).(*slog.Logger); ok {
		return l
	}
	return logger
}

func main() {
	logger.Info("listening", slog.String("addr", ":8080"))
	if err := http.ListenAndServe(":8080", router()); err != nil {
		logger.Error("server stopped", slog.Any("error", err))
		os.Exit(1)
	}
}

// accessLog gives each request a logger with its request ID and writes one line when
// the request is done.
func accessLog(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		id := requestID(r)
		w.Header().Set("X-Request-ID", id)
		l := logger.With(slog.String("request_id", id))
		ww := middleware.NewWrapResponseWriter(w, r.ProtoMajor)
		start := time.Now()
		next.ServeHTTP(ww, r.WithContext(context.WithValue(r.Context(), loggerKey{}, l)))
		l.Info("request",
			slog.String("method", r.Method),
			slog.String("path", r.URL.Path),
			slog.Int("status", ww.Status()),
			slog.Float64("duration_ms", float64(time.Since(start).Microseconds())/1000),
		)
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
			logFor(r.Context()).Error("daily report failed", slog.Any("error", err))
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

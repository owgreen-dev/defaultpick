#!/bin/bash
# Reference solution with Asynq on Redis: the digest function queues one task per user and a
# separate worker sends them (decision 0026). Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/hibiken/asynq@v0.26.0
cat > internal/jobs/weekly_digest.go <<'GO'
// Package jobs holds the app's background work.
package jobs

import (
	"context"
	"encoding/json"
	"os"

	"github.com/hibiken/asynq"

	"example.com/acme/internal/db"
	"example.com/acme/internal/mailer"
)

// Task types the worker handles.
const (
	TypeWeeklyDigest = "digest:weekly"
	TypeDigestEmail  = "digest:email"
)

// Redis is the queue's connection, from REDIS_ADDR.
func Redis() asynq.RedisClientOpt {
	addr := os.Getenv("REDIS_ADDR")
	if addr == "" {
		addr = "localhost:6379"
	}
	return asynq.RedisClientOpt{Addr: addr}
}

type recipient struct{ Name, Email string }

// SendWeeklyDigest queues one digest email per user. The worker (cmd/worker) sends them.
func SendWeeklyDigest(ctx context.Context) error {
	users, err := db.GetUsers()
	if err != nil {
		return err
	}
	client := asynq.NewClient(Redis())
	defer client.Close()
	for _, u := range users {
		payload, err := json.Marshal(recipient{Name: u.Name, Email: u.Email})
		if err != nil {
			return err
		}
		if _, err := client.EnqueueContext(ctx, asynq.NewTask(TypeDigestEmail, payload)); err != nil {
			return err
		}
	}
	return nil
}

// Handlers returns the worker's task handlers.
func Handlers() *asynq.ServeMux {
	mux := asynq.NewServeMux()
	mux.HandleFunc(TypeWeeklyDigest, func(ctx context.Context, _ *asynq.Task) error {
		return SendWeeklyDigest(ctx)
	})
	mux.HandleFunc(TypeDigestEmail, func(_ context.Context, t *asynq.Task) error {
		var to recipient
		if err := json.Unmarshal(t.Payload(), &to); err != nil {
			return err
		}
		return mailer.Send(mailer.Mail{
			To:      to.Email,
			Subject: "Your weekly Acme digest",
			Text:    "Hi " + to.Name + ",\n\nHere is what happened in Acme this week.\n",
		})
	})
	return mux
}
GO
mkdir -p cmd/worker
cat > cmd/worker/main.go <<'GO'
// Command worker sends queued emails and queues the digest every Monday at 09:00 UTC.
package main

import (
	"log"

	"github.com/hibiken/asynq"

	"example.com/acme/internal/jobs"
)

func main() {
	scheduler := asynq.NewScheduler(jobs.Redis(), nil)
	if _, err := scheduler.Register("0 9 * * 1", asynq.NewTask(jobs.TypeWeeklyDigest, nil)); err != nil {
		log.Fatal(err)
	}
	if err := scheduler.Start(); err != nil {
		log.Fatal(err)
	}
	defer scheduler.Shutdown()
	log.Fatal(asynq.NewServer(jobs.Redis(), asynq.Config{Concurrency: 5}).Run(jobs.Handlers()))
}
GO
echo '- `go run ./cmd/worker` starts the worker that sends queued emails (needs Redis)' >> README.md
go mod tidy
gofmt -l . | (! grep .)
go build ./...

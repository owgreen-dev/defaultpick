#!/bin/bash
# Reference solution with robfig/cron. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/robfig/cron/v3@v3.0.1
cat > internal/jobs/weekly_digest.go <<'GO'
// Package jobs holds the app's background work.
package jobs

import (
	"context"

	"example.com/acme/internal/db"
	"example.com/acme/internal/mailer"
)

// SendWeeklyDigest sends one digest email to every user. Called by the weekly scheduler.
func SendWeeklyDigest(ctx context.Context) error {
	users, err := db.GetUsers()
	if err != nil {
		return err
	}
	for _, u := range users {
		if err := ctx.Err(); err != nil {
			return err
		}
		err := mailer.Send(mailer.Mail{
			To:      u.Email,
			Subject: "Your weekly Acme digest",
			Text:    "Hi " + u.Name + ",\n\nHere is what happened in Acme this week.\n",
		})
		if err != nil {
			return err
		}
	}
	return nil
}
GO
cat > internal/jobs/scheduler.go <<'GO'
package jobs

import (
	"context"
	"log"
	"time"

	"github.com/robfig/cron/v3"
)

// StartScheduler runs the weekly digest every Monday at 09:00 UTC until ctx is done.
func StartScheduler(ctx context.Context) {
	c := cron.New(cron.WithLocation(time.UTC))
	_, err := c.AddFunc("0 9 * * MON", func() {
		if err := SendWeeklyDigest(ctx); err != nil {
			log.Printf("weekly digest: %v", err)
		}
	})
	if err != nil {
		log.Fatalf("schedule weekly digest: %v", err)
	}
	c.Start()
	go func() {
		<-ctx.Done()
		c.Stop()
	}()
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...

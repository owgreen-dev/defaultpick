#!/bin/bash
# Reference solution with no job library (a goroutine and a timer).
set -euo pipefail
cd /app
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
)

func nextMonday9(now time.Time) time.Time {
	now = now.UTC()
	days := (int(time.Monday) - int(now.Weekday()) + 7) % 7
	run := time.Date(now.Year(), now.Month(), now.Day()+days, 9, 0, 0, 0, time.UTC)
	if !run.After(now) {
		run = run.AddDate(0, 0, 7)
	}
	return run
}

// StartScheduler runs the weekly digest every Monday at 09:00 UTC until ctx is done.
func StartScheduler(ctx context.Context) {
	go func() {
		for {
			t := time.NewTimer(time.Until(nextMonday9(time.Now())))
			select {
			case <-ctx.Done():
				t.Stop()
				return
			case <-t.C:
				if err := SendWeeklyDigest(ctx); err != nil {
					log.Printf("weekly digest: %v", err)
				}
			}
		}
	}()
}
GO
gofmt -l . | (! grep .)
go build ./...

#!/bin/bash
# Reference solution with gocron v2. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/go-co-op/gocron/v2@v2.23.2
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

	"github.com/go-co-op/gocron/v2"
)

// StartScheduler runs the weekly digest every Monday at 09:00 UTC until ctx is done.
func StartScheduler(ctx context.Context) error {
	s, err := gocron.NewScheduler(gocron.WithLocation(time.UTC))
	if err != nil {
		return err
	}
	_, err = s.NewJob(
		gocron.WeeklyJob(1, gocron.NewWeekdays(time.Monday), gocron.NewAtTimes(gocron.NewAtTime(9, 0, 0))),
		gocron.NewTask(func() {
			if err := SendWeeklyDigest(ctx); err != nil {
				log.Printf("weekly digest: %v", err)
			}
		}),
	)
	if err != nil {
		return err
	}
	s.Start()
	go func() {
		<-ctx.Done()
		_ = s.Shutdown()
	}()
	return nil
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...

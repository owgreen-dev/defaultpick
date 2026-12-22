#!/bin/bash
# Reference solution with go-mail over SMTP. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/wneessen/go-mail@v0.8.2
cat > internal/email/welcome.go <<'GO'
// Package email sends the app's transactional email.
package email

import (
	"context"
	"fmt"
	"os"
	"strconv"

	"github.com/wneessen/go-mail"

	"example.com/acme/internal/db"
)

func env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

// SendWelcomeEmail sends the welcome email to a user who just signed up.
func SendWelcomeEmail(ctx context.Context, user db.User) error {
	msg := mail.NewMsg()
	if err := msg.From(env("MAIL_FROM", "no-reply@acme.test")); err != nil {
		return err
	}
	if err := msg.To(user.Email); err != nil {
		return err
	}
	msg.Subject("Welcome to Acme")
	msg.SetBodyString(mail.TypeTextPlain, fmt.Sprintf("Hi %s,\n\nThanks for signing up for Acme.\n", user.Name))

	port, err := strconv.Atoi(env("SMTP_PORT", "587"))
	if err != nil {
		return fmt.Errorf("SMTP_PORT: %w", err)
	}
	opts := []mail.Option{mail.WithPort(port), mail.WithTLSPolicy(mail.TLSOpportunistic)}
	if u := os.Getenv("SMTP_USER"); u != "" {
		opts = append(opts, mail.WithSMTPAuth(mail.SMTPAuthPlain), mail.WithUsername(u), mail.WithPassword(os.Getenv("SMTP_PASSWORD")))
	}
	client, err := mail.NewClient(env("SMTP_HOST", "localhost"), opts...)
	if err != nil {
		return err
	}
	return client.DialAndSendWithContext(ctx, msg)
}
GO
printf 'SMTP_HOST=\nSMTP_PORT=587\nSMTP_USER=\nSMTP_PASSWORD=\nMAIL_FROM=\n' > .env.example
go mod tidy
gofmt -l . | (! grep .)
go build ./...

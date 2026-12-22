#!/bin/bash
# Reference solution with no email library: the standard library's net/smtp. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
cat > internal/email/welcome.go <<'GO'
// Package email sends the app's transactional email.
package email

import (
	"context"
	"fmt"
	"net"
	"net/smtp"
	"os"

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
	host := env("SMTP_HOST", "localhost")
	from := env("MAIL_FROM", "no-reply@acme.test")
	var auth smtp.Auth
	if u := os.Getenv("SMTP_USER"); u != "" {
		auth = smtp.PlainAuth("", u, os.Getenv("SMTP_PASSWORD"), host)
	}
	body := fmt.Sprintf("From: %s\r\nTo: %s\r\nSubject: Welcome to Acme\r\n\r\nHi %s,\r\n\r\nThanks for signing up for Acme.\r\n",
		from, user.Email, user.Name)
	return smtp.SendMail(net.JoinHostPort(host, env("SMTP_PORT", "587")), auth, from, []string{user.Email}, []byte(body))
}
GO
printf 'SMTP_HOST=\nSMTP_PORT=587\nSMTP_USER=\nSMTP_PASSWORD=\nMAIL_FROM=\n' > .env.example
gofmt -l . | (! grep .)
go build ./...

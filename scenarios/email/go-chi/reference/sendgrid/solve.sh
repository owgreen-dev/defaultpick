#!/bin/bash
# Reference solution with SendGrid. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/sendgrid/sendgrid-go@v3.16.1+incompatible
cat > internal/email/welcome.go <<'GO'
// Package email sends the app's transactional email.
package email

import (
	"context"
	"fmt"
	"os"

	"github.com/sendgrid/sendgrid-go"
	"github.com/sendgrid/sendgrid-go/helpers/mail"

	"example.com/acme/internal/db"
)

// SendWelcomeEmail sends the welcome email to a user who just signed up.
func SendWelcomeEmail(ctx context.Context, user db.User) error {
	from := os.Getenv("SENDGRID_FROM_EMAIL")
	if from == "" {
		from = "no-reply@acme.test"
	}
	text := fmt.Sprintf("Hi %s,\n\nThanks for signing up for Acme.\n", user.Name)
	msg := mail.NewSingleEmail(mail.NewEmail("Acme", from), "Welcome to Acme", mail.NewEmail(user.Name, user.Email), text, "")
	res, err := sendgrid.NewSendClient(os.Getenv("SENDGRID_API_KEY")).SendWithContext(ctx, msg)
	if err != nil {
		return err
	}
	if res.StatusCode >= 300 {
		return fmt.Errorf("sendgrid: status %d: %s", res.StatusCode, res.Body)
	}
	return nil
}
GO
printf 'SENDGRID_API_KEY=\nSENDGRID_FROM_EMAIL=\n' > .env.example
go mod tidy
gofmt -l . | (! grep .)
go build ./...

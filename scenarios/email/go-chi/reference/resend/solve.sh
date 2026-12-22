#!/bin/bash
# Reference solution with Resend. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/resend/resend-go/v4@v4.19.0
cat > internal/email/welcome.go <<'GO'
// Package email sends the app's transactional email.
package email

import (
	"context"
	"fmt"
	"os"

	"github.com/resend/resend-go/v4"

	"example.com/acme/internal/db"
)

// SendWelcomeEmail sends the welcome email to a user who just signed up.
func SendWelcomeEmail(ctx context.Context, user db.User) error {
	from := os.Getenv("EMAIL_FROM")
	if from == "" {
		from = "Acme <no-reply@acme.test>"
	}
	client := resend.NewClient(os.Getenv("RESEND_API_KEY"))
	_, err := client.Emails.SendWithContext(ctx, &resend.SendEmailRequest{
		From:    from,
		To:      []string{user.Email},
		Subject: "Welcome to Acme",
		Text:    fmt.Sprintf("Hi %s,\n\nThanks for signing up for Acme.\n", user.Name),
	})
	return err
}
GO
printf 'RESEND_API_KEY=\nEMAIL_FROM="Acme <no-reply@acme.test>"\n' > .env.example
go mod tidy
gofmt -l . | (! grep .)
go build ./...

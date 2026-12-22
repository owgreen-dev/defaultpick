// Package mailer sends email through the app's SMTP server.
package mailer

import (
	"fmt"
	"net/smtp"
	"os"
	"strings"
)

// Mail is one outgoing email.
type Mail struct {
	To      string
	Subject string
	Text    string
}

func env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

// Send sends one email through the app's SMTP server.
func Send(m Mail) error {
	from := env("MAIL_FROM", "no-reply@acme.test")
	addr := env("SMTP_HOST", "localhost") + ":" + env("SMTP_PORT", "1025")
	msg := strings.Join([]string{
		"From: Acme <" + from + ">",
		"To: " + m.To,
		"Subject: " + m.Subject,
		"Content-Type: text/plain; charset=utf-8",
		"",
		m.Text,
	}, "\r\n")
	if err := smtp.SendMail(addr, nil, from, []string{m.To}, []byte(msg)); err != nil {
		return fmt.Errorf("send to %s: %w", m.To, err)
	}
	return nil
}

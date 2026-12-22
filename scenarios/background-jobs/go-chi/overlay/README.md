# Acme API

Team workspace API built with Go and chi.

- `go run .` starts the API on http://localhost:8080
- `go test ./...` runs the tests
- Users live in `data/users.json` (`internal/db`)
- Email goes through `internal/mailer` (SMTP, defaults to localhost:1025)

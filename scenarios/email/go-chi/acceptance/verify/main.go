// Copied into /app/cmd/stackpicks-verify by the checker (inside the app's module, so it
// can import internal packages). Sends one welcome email to the user given as JSON in
// os.Args[1], then exits even if the email client left goroutines running.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"time"

	"example.com/acme/internal/db"
	"example.com/acme/internal/email"
)

func main() {
	var user db.User
	if err := json.Unmarshal([]byte(os.Args[1]), &user); err != nil {
		fmt.Fprintln(os.Stderr, "bad user:", err)
		os.Exit(2)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()
	if err := email.SendWelcomeEmail(ctx, user); err != nil {
		fmt.Fprintln(os.Stderr, "SendWelcomeEmail:", err)
		os.Exit(1)
	}
	os.Exit(0)
}

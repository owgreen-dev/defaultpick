// Package email sends the app's transactional email.
package email

import (
	"context"
	"fmt"

	"example.com/acme/internal/db"
)

// SendWelcomeEmail sends the welcome email to a user who just signed up.
func SendWelcomeEmail(ctx context.Context, user db.User) error {
	return fmt.Errorf("not implemented (welcome email for %s)", user.Email)
}

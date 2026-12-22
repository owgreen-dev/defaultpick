// Package jobs holds the app's background work.
package jobs

import (
	"context"
	"errors"
)

// SendWeeklyDigest sends the weekly digest email to every user.
func SendWeeklyDigest(ctx context.Context) error {
	return errors.New("not implemented")
}

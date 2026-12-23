// Package rates reads exchange rates from the partner API at RATES_API_URL.
//
// GET {RATES_API_URL}/rates?base=USD&quote=EUR returns
// {"base": "USD", "quote": "EUR", "rate": 0.92}.
package rates

import (
	"context"
	"errors"
)

// GetRate returns how many units of quote one unit of base buys. It returns an error
// if the partner API can't provide the rate.
func GetRate(ctx context.Context, base, quote string) (float64, error) {
	_ = ctx
	_, _ = base, quote
	return 0, errors.New("not implemented")
}

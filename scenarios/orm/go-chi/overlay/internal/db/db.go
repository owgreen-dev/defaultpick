// Package db reads and writes the workspace's users. Deploy scripts and other programs call
// Migrate, GetUsers and CreateUser directly, so each must work on its own, without the app
// running.
package db

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
)

// User is one workspace member.
type User struct {
	ID        string `json:"id"`
	Name      string `json:"name"`
	Email     string `json:"email"`
	CreatedAt string `json:"createdAt"`
}

// NewUser is what CreateUser needs.
type NewUser struct {
	Name  string `json:"name"`
	Email string `json:"email"`
}

// usersFile is the path to the users store. Override with USERS_FILE.
func usersFile() string {
	if f := os.Getenv("USERS_FILE"); f != "" {
		return f
	}
	return filepath.Join("data", "users.json")
}

// Migrate creates or updates the database schema. It runs on every deploy, so it must
// be safe to run twice.
func Migrate(ctx context.Context) error {
	return errors.New("not implemented")
}

// GetUsers returns every user in the workspace.
func GetUsers(ctx context.Context) ([]User, error) {
	raw, err := os.ReadFile(usersFile())
	if err != nil {
		return nil, err
	}
	var users []User
	err = json.Unmarshal(raw, &users)
	return users, err
}

// CreateUser saves a new user and returns it.
func CreateUser(ctx context.Context, in NewUser) (User, error) {
	return User{}, fmt.Errorf("not implemented (CreateUser %s)", in.Email)
}

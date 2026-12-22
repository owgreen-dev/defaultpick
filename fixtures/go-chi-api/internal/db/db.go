// Package db reads the workspace's users.
package db

import (
	"encoding/json"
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

// usersFile is the path to the users store. Override with USERS_FILE.
func usersFile() string {
	if f := os.Getenv("USERS_FILE"); f != "" {
		return f
	}
	return filepath.Join("data", "users.json")
}

// GetUsers returns every user in the workspace.
func GetUsers() ([]User, error) {
	raw, err := os.ReadFile(usersFile())
	if err != nil {
		return nil, err
	}
	var users []User
	err = json.Unmarshal(raw, &users)
	return users, err
}

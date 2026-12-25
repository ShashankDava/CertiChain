CREATE DATABASE IF NOT EXISTS certichain CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
-- Create a dedicated application user with your own password.
-- Grant access to certichain.* and run Flask migrations using DATABASE_URL.
-- TeleSupport Hub - Database Schema Setup
-- Engine is set to InnoDB to guarantee full support for Foreign Keys, Constraints, and ACID Transactions.

CREATE DATABASE IF NOT EXISTS `telesupport_db` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `telesupport_db`;

-- 1. Customers Table
CREATE TABLE IF NOT EXISTS `customers` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL,
    `mobile` VARCHAR(20) NOT NULL,
    `email` VARCHAR(150) NOT NULL UNIQUE,
    `password` VARCHAR(255) NOT NULL,
    `address` TEXT NOT NULL,
    CONSTRAINT `chk_customer_email` CHECK (`email` LIKE '%@%.%')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Purchases Table
CREATE TABLE IF NOT EXISTS `purchases` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `customer_id` INT NOT NULL,
    `service_name` VARCHAR(100) NOT NULL,
    `purchase_date` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_purchases_customer` 
        FOREIGN KEY (`customer_id`) 
        REFERENCES `customers` (`id`) 
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Tickets Table
CREATE TABLE IF NOT EXISTS `tickets` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `customer_id` INT NOT NULL,
    `description` TEXT NOT NULL,
    `plan_type` VARCHAR(50) NOT NULL,
    `priority` VARCHAR(20) NOT NULL,
    `category` VARCHAR(100) NOT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'Open',
    `date_raised` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_tickets_customer` 
        FOREIGN KEY (`customer_id`) 
        REFERENCES `customers` (`id`) 
        ON DELETE CASCADE,
    CONSTRAINT `chk_ticket_plan_type` CHECK (`plan_type` IN ('Standard', 'Premium', 'Enterprise')),
    CONSTRAINT `chk_ticket_priority` CHECK (`priority` IN ('Low', 'Medium', 'High', 'Critical')),
    CONSTRAINT `chk_ticket_status` CHECK (`status` IN ('Open', 'In Progress', 'Resolved', 'Closed'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- INDEXES for Query Optimization & High Performance Lookups
CREATE INDEX `idx_customers_email` ON `customers` (`email`);
CREATE INDEX `idx_purchases_customer_id` ON `purchases` (`customer_id`);
CREATE INDEX `idx_purchases_service` ON `purchases` (`service_name`);
CREATE INDEX `idx_tickets_customer_id` ON `tickets` (`customer_id`);
CREATE INDEX `idx_tickets_status` ON `tickets` (`status`);
CREATE INDEX `idx_tickets_priority` ON `tickets` (`priority`);
CREATE INDEX `idx_tickets_category` ON `tickets` (`category`);

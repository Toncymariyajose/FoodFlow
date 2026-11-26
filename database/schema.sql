CREATE DATABASE foodflow
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS
'foodflow_app'@'localhost'
IDENTIFIED BY 'FoodFlow@2026!';

GRANT ALL PRIVILEGES ON foodflow.*
TO 'foodflow_app'@'localhost';

FLUSH PRIVILEGES;

USE foodflow;
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,

    full_name VARCHAR(100) NOT NULL,

    email VARCHAR(150) NOT NULL UNIQUE,

    password_hash VARCHAR(255) NOT NULL,

    role ENUM(
        'admin',
        'salesman',
        'production',
        'accountant',
        'owner'
    ) NOT NULL,

    is_active BOOLEAN DEFAULT TRUE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,

    customer_name VARCHAR(150) NOT NULL,

    customer_type ENUM(
        'retailer',
        'distributor'
    ) NOT NULL,

    gstin VARCHAR(15) UNIQUE,

    state VARCHAR(100) NOT NULL,

    state_code CHAR(2) NOT NULL,

    address TEXT,

    phone VARCHAR(15),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE suppliers (
    supplier_id INT AUTO_INCREMENT PRIMARY KEY,

    supplier_name VARCHAR(150) NOT NULL,

    gstin VARCHAR(15) UNIQUE,

    state VARCHAR(100),

    phone VARCHAR(15),

    address TEXT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,

    product_name VARCHAR(150) NOT NULL,

    pack_size_g INT NOT NULL,

    selling_price DECIMAL(12,2) NOT NULL,

    gst_rate DECIMAL(5,2) NOT NULL DEFAULT 5.00,

    hsn_code VARCHAR(10),

    is_active BOOLEAN DEFAULT TRUE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE KEY unique_product_pack (
        product_name,
        pack_size_g
    )
);
CREATE TABLE inventory_items (
    item_id INT AUTO_INCREMENT PRIMARY KEY,

    item_name VARCHAR(150) NOT NULL UNIQUE,

    item_type ENUM(
        'raw_material',
        'packaging',
        'finished_good'
    ) NOT NULL,

    base_unit ENUM(
        'kg',
        'litre',
        'piece',
        'packet'
    ) NOT NULL,

    product_id INT UNIQUE,

    reorder_level DECIMAL(14,3) DEFAULT 0,

    is_active BOOLEAN DEFAULT TRUE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_inventory_product
    FOREIGN KEY (product_id)
    REFERENCES products(product_id),

    CONSTRAINT chk_inventory_product
    CHECK (
        (item_type = 'finished_good' AND product_id IS NOT NULL)
        OR
        (item_type <> 'finished_good' AND product_id IS NULL)
    )
);
CREATE TABLE bom (
    bom_id INT AUTO_INCREMENT PRIMARY KEY,

    product_id INT NOT NULL,

    version_no INT NOT NULL DEFAULT 1,

    batch_size INT NOT NULL,

    expected_output INT NOT NULL,

    is_active BOOLEAN DEFAULT TRUE,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (product_id)
    REFERENCES products(product_id),

    UNIQUE KEY unique_bom_version (
        product_id,
        version_no
    )
);
CREATE TABLE bom_items (
    bom_item_id INT AUTO_INCREMENT PRIMARY KEY,

    bom_id INT NOT NULL,

    item_id INT NOT NULL,

    quantity_required DECIMAL(14,3) NOT NULL,

    unit VARCHAR(20) NOT NULL,

    FOREIGN KEY (bom_id)
    REFERENCES bom(bom_id),

    FOREIGN KEY (item_id)
    REFERENCES inventory_items(item_id),

    UNIQUE KEY unique_bom_item (
        bom_id,
        item_id
    )
);
CREATE TABLE stock_ledger (
    ledger_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    item_id INT NOT NULL,

    transaction_type VARCHAR(30) NOT NULL,

    quantity_in DECIMAL(14,3) DEFAULT 0,

    quantity_out DECIMAL(14,3) DEFAULT 0,

    unit_cost DECIMAL(14,4) DEFAULT 0,

    source_type VARCHAR(30) NOT NULL,

    source_id BIGINT,

    created_by INT,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (item_id)
    REFERENCES inventory_items(item_id),

    FOREIGN KEY (created_by)
    REFERENCES users(user_id),

    CHECK (quantity_in >= 0),

    CHECK (quantity_out >= 0),

    CHECK (
        (quantity_in > 0 AND quantity_out = 0)
        OR
        (quantity_out > 0 AND quantity_in = 0)
    )
);
CREATE TABLE audit_logs (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,

    user_id INT,

    action VARCHAR(100) NOT NULL,

    table_name VARCHAR(100),

    record_id BIGINT,

    old_values JSON,

    new_values JSON,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
    REFERENCES users(user_id)
);
CREATE INDEX idx_customer_type
ON customers(customer_type);

CREATE INDEX idx_inventory_type
ON inventory_items(item_type);

CREATE INDEX idx_stock_item_date
ON stock_ledger(item_id, created_at);

CREATE INDEX idx_audit_date
ON audit_logs(created_at);
SHOW TABLES;
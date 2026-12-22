-- Campus Meal Pass — PostgreSQL Source-of-Truth Schema
-- All monetary amounts are stored as BIGINT integer paise (INR 1 = 100 paise).

CREATE TABLE IF NOT EXISTS users (
    id              VARCHAR(64) PRIMARY KEY,
    phone           VARCHAR(16) NOT NULL UNIQUE,
    full_name       VARCHAR(120) NOT NULL,
    role            VARCHAR(24) NOT NULL CHECK (role IN ('student', 'kitchen', 'delivery', 'admin')),
    email           VARCHAR(160),
    is_student_verified BOOLEAN NOT NULL DEFAULT FALSE,
    credit_balance_paise BIGINT NOT NULL DEFAULT 0 CHECK (credit_balance_paise >= 0),
    drop_point      VARCHAR(80) NOT NULL DEFAULT 'Hostel Block A',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS student_verifications (
    id              VARCHAR(64) PRIMARY KEY,
    user_id         VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    method          VARCHAR(24) NOT NULL CHECK (method IN ('college_email', 'id_card')),
    college_email   VARCHAR(160),
    id_card_filename VARCHAR(255),
    status          VARCHAR(24) NOT NULL CHECK (status IN ('pending', 'verified', 'rejected')),
    reviewer_note   TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    reviewed_at     TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS kitchens (
    id                  VARCHAR(64) PRIMARY KEY,
    owner_user_id       VARCHAR(64) REFERENCES users(id) ON DELETE SET NULL,
    name                VARCHAR(140) NOT NULL,
    tagline             VARCHAR(220) NOT NULL,
    area                VARCHAR(120) NOT NULL,
    latitude            DOUBLE PRECISION NOT NULL,
    longitude           DOUBLE PRECISION NOT NULL,
    distance_km         DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    is_pure_veg         BOOLEAN NOT NULL DEFAULT FALSE,
    hygiene_rating      VARCHAR(32) NOT NULL DEFAULT 'A+ Verified',
    avg_rating          DOUBLE PRECISION NOT NULL DEFAULT 4.5,
    total_ratings       INTEGER NOT NULL DEFAULT 0,
    fssai_number        VARCHAR(32) NOT NULL,
    gstin               VARCHAR(24),
    bank_account_masked VARCHAR(32) NOT NULL DEFAULT 'XXXX-XXXX-4321',
    bank_ifsc_masked    VARCHAR(24) NOT NULL DEFAULT 'SBIN000XXXX',
    onboarding_status   VARCHAR(24) NOT NULL CHECK (onboarding_status IN ('pending', 'under_review', 'verified', 'rejected')),
    onboarding_note     TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS subscriptions (
    id                  VARCHAR(64) PRIMARY KEY,
    user_id             VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kitchen_id          VARCHAR(64) NOT NULL REFERENCES kitchens(id) ON DELETE CASCADE,
    duration_key        VARCHAR(16) NOT NULL CHECK (duration_key IN ('7d', '15d', '30d', '365d')),
    days_total          INTEGER NOT NULL,
    meal_types_csv      VARCHAR(64) NOT NULL,
    is_nonveg           BOOLEAN NOT NULL DEFAULT FALSE,
    is_student_verified BOOLEAN NOT NULL DEFAULT FALSE,
    start_date          DATE NOT NULL,
    end_date            DATE NOT NULL,
    paused_days         INTEGER NOT NULL DEFAULT 0,
    status              VARCHAR(24) NOT NULL CHECK (status IN ('active', 'paused', 'completed', 'cancelled')),
    drop_point          VARCHAR(120) NOT NULL,
    time_slot           VARCHAR(40) NOT NULL,
    total_paid_paise    BIGINT NOT NULL CHECK (total_paid_paise >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meal_slots (
    id                  VARCHAR(64) PRIMARY KEY,
    subscription_id     VARCHAR(64) NOT NULL REFERENCES subscriptions(id) ON DELETE CASCADE,
    user_id             VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kitchen_id          VARCHAR(64) NOT NULL REFERENCES kitchens(id) ON DELETE CASCADE,
    meal_date           DATE NOT NULL,
    meal_type           VARCHAR(16) NOT NULL CHECK (meal_type IN ('breakfast', 'lunch', 'dinner')),
    is_nonveg           BOOLEAN NOT NULL DEFAULT FALSE,
    dish_name           VARCHAR(180) NOT NULL,
    list_price_paise    BIGINT NOT NULL,
    paid_price_paise    BIGINT NOT NULL,
    state               VARCHAR(24) NOT NULL CHECK (state IN ('scheduled', 'confirmed', 'skipped', 'locked', 'delivered', 'paused')),
    drop_point          VARCHAR(120) NOT NULL,
    time_slot           VARCHAR(40) NOT NULL,
    delivery_status     VARCHAR(24) NOT NULL DEFAULT 'scheduled' CHECK (delivery_status IN ('scheduled', 'preparing', 'picked_up', 'arrived', 'delivered')),
    handover_code       VARCHAR(4) NOT NULL,
    rating              INTEGER CHECK (rating BETWEEN 1 AND 5),
    rating_comment      TEXT,
    mcp_order_id        VARCHAR(80),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_meal_slot_sub_date_type UNIQUE (subscription_id, meal_date, meal_type)
);

CREATE INDEX IF NOT EXISTS idx_meal_slots_kitchen_date ON meal_slots (kitchen_id, meal_date, meal_type);
CREATE INDEX IF NOT EXISTS idx_meal_slots_user_date ON meal_slots (user_id, meal_date);

CREATE TABLE IF NOT EXISTS payments (
    id              VARCHAR(64) PRIMARY KEY,
    user_id         VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subscription_id VARCHAR(64) REFERENCES subscriptions(id) ON DELETE SET NULL,
    amount_paise    BIGINT NOT NULL CHECK (amount_paise >= 0),
    method          VARCHAR(32) NOT NULL,
    status          VARCHAR(24) NOT NULL CHECK (status IN ('simulated_paid', 'pending', 'refunded')),
    reference_id    VARCHAR(80) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Append-only credit ledger (never UPDATE or DELETE rows)
CREATE TABLE IF NOT EXISTS credit_ledger (
    id              VARCHAR(64) PRIMARY KEY,
    user_id         VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    meal_slot_id    VARCHAR(64) REFERENCES meal_slots(id) ON DELETE SET NULL,
    event_type      VARCHAR(40) NOT NULL CHECK (event_type IN ('skip_credit', 'skip_reversal', 'admin_refund', 'plan_credit_used')),
    amount_paise    BIGINT NOT NULL, -- positive adds credit, negative removes credit
    idempotency_key VARCHAR(120) UNIQUE,
    note            TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS complaints (
    id              VARCHAR(64) PRIMARY KEY,
    user_id         VARCHAR(64) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kitchen_id      VARCHAR(64) REFERENCES kitchens(id) ON DELETE SET NULL,
    meal_slot_id    VARCHAR(64) REFERENCES meal_slots(id) ON DELETE SET NULL,
    category        VARCHAR(40) NOT NULL,
    description     TEXT NOT NULL,
    status          VARCHAR(24) NOT NULL CHECK (status IN ('open', 'refunded', 'resolved')),
    refund_paise    BIGINT NOT NULL DEFAULT 0,
    resolution_note TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at     TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS kitchen_service_reports (
    id              VARCHAR(64) PRIMARY KEY,
    kitchen_id      VARCHAR(64) NOT NULL REFERENCES kitchens(id) ON DELETE CASCADE,
    meal_date       DATE NOT NULL,
    meal_type       VARCHAR(16) NOT NULL CHECK (meal_type IN ('breakfast', 'lunch', 'dinner')),
    prepared_count  INTEGER NOT NULL CHECK (prepared_count >= 0),
    leftover_count  INTEGER NOT NULL CHECK (leftover_count >= 0),
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_service_report_kitchen_date_type UNIQUE (kitchen_id, meal_date, meal_type)
);

CREATE TABLE IF NOT EXISTS outbox (
    id              VARCHAR(64) PRIMARY KEY,
    event_type      VARCHAR(64) NOT NULL,
    aggregate_id    VARCHAR(64) NOT NULL,
    payload_json    TEXT NOT NULL,
    status          VARCHAR(24) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processed', 'failed')),
    attempts        INTEGER NOT NULL DEFAULT 0,
    last_error      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processed_at    TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_outbox_status ON outbox (status, created_at);

CREATE TABLE IF NOT EXISTS mcp_activity_logs (
    id              VARCHAR(64) PRIMARY KEY,
    provider        VARCHAR(32) NOT NULL,
    is_simulated    BOOLEAN NOT NULL DEFAULT TRUE,
    meal_slot_id    VARCHAR(64),
    tool_name       VARCHAR(64) NOT NULL,
    request_json    TEXT NOT NULL,
    response_json   TEXT NOT NULL,
    status          VARCHAR(24) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

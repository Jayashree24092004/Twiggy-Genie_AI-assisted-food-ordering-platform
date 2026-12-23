-- Enable Row-Level Security (RLS) on user-scoped tables in Neon PostgreSQL.
-- Set `SET LOCAL app.current_user_id = '<user_id>';` per transaction in the app DB session.

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE carts ENABLE ROW LEVEL SECURITY;
ALTER TABLE cart_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_confirmations ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_status_events ENABLE ROW LEVEL SECURITY;

-- Users can only read/update their own user row
CREATE POLICY users_self_isolation ON users
    USING (id = current_setting('app.current_user_id', true));

-- Carts & CartItems scoped to authenticated user
CREATE POLICY carts_user_isolation ON carts
    USING (user_id = current_setting('app.current_user_id', true));

CREATE POLICY cart_items_user_isolation ON cart_items
    USING (
        cart_id IN (
            SELECT id FROM carts WHERE user_id = current_setting('app.current_user_id', true)
        )
    );

-- Orders, OrderItems, OrderConfirmations, OrderStatusEvents scoped to authenticated user
CREATE POLICY orders_user_isolation ON orders
    USING (user_id = current_setting('app.current_user_id', true));

CREATE POLICY order_items_user_isolation ON order_items
    USING (
        order_id IN (
            SELECT id FROM orders WHERE user_id = current_setting('app.current_user_id', true)
        )
    );

CREATE POLICY order_confirmations_user_isolation ON order_confirmations
    USING (user_id = current_setting('app.current_user_id', true));

CREATE POLICY order_status_events_user_isolation ON order_status_events
    USING (
        order_id IN (
            SELECT id FROM orders WHERE user_id = current_setting('app.current_user_id', true)
        )
    );

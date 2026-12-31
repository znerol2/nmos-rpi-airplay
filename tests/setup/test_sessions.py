"""How long a login lasts, and how it ends."""


def is_logged_in(gateway, cookie):
    return 'name="country"' in gateway.get("/settings", cookie=cookie).text


def test_a_session_ends_after_30_idle_minutes(gateway, clock):
    gateway.set_up()
    cookie = gateway.log_in()
    clock.advance(29)
    assert is_logged_in(gateway, cookie)
    clock.advance(31)
    assert not is_logged_in(gateway, cookie)


def test_a_session_ends_12_hours_after_the_login_however_busy(gateway, clock):
    gateway.set_up()
    cookie = gateway.log_in()
    for _ in range(28):
        clock.advance(25)
        assert is_logged_in(gateway, cookie)
    clock.advance(25)
    assert not is_logged_in(gateway, cookie)


def test_status_refreshes_dont_keep_a_session_alive(gateway, clock):
    gateway.set_up()
    cookie = gateway.log_in()
    clock.advance(20)
    gateway.get("/", cookie=cookie)
    clock.advance(20)
    assert not is_logged_in(gateway, cookie)


def test_an_expired_session_is_gone_after_the_next_login(gateway, clock):
    gateway.set_up()
    gateway.log_in()
    clock.advance(31)
    cookie = gateway.log_in()
    assert list(gateway.sessions.times) == [cookie.removeprefix("session=")]


def test_logout_ends_only_its_own_session_and_clears_the_cookie(gateway):
    gateway.set_up()
    mine = gateway.log_in()
    other = gateway.log_in()
    response = gateway.post("/logout", {}, cookie=mine)
    assert response.status == 303
    assert response.headers["Location"] == "/"
    assert response.headers["Set-Cookie"].startswith("session=; Max-Age=0;")
    assert not is_logged_in(gateway, mine)
    assert is_logged_in(gateway, other)


def test_live_status_refreshes_dont_keep_a_session_alive(gateway, clock):
    gateway.set_up()
    cookie = gateway.log_in()
    clock.advance(20)
    gateway.get("/", cookie=f"{cookie}; live=1")
    gateway.get("/diagnostics", cookie=f"{cookie}; live=1")
    clock.advance(20)
    assert not is_logged_in(gateway, cookie)

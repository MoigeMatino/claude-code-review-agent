# ratelimit

A token-bucket rate limiter for an API gateway, one bucket per client, with limits read from a
small config file.

    [limits]
    default = 60/minute
    reports = 5/second

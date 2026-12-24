
"""Restricted Alpaca historical market data transport.

Read-only historical bars endpoint.
No trading or account operations.
Requires separate cohort authorization.
"""

import os
import ssl
import http.client

from datetime import datetime,timedelta,timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

VERSION="E005E.5.1E.10.3G.4A"

MODE="READONLY_MARKET_DATA_TRANSPORT"

HOST="data.alpaca.markets"

PATH="/v2/stocks/bars"

ENDPOINT="https://"+HOST+PATH

MAX_RESPONSE_BYTES=16*1024*1024

EASTERN=ZoneInfo("America/New_York")


def require(condition,message):

    if not condition:
        raise ValueError(message)


def validate_request(endpoint,params,allowed_dates):

    require(
        endpoint==ENDPOINT,
        "Unauthorized endpoint"
    )

    required={
        "symbols","timeframe","feed",
        "adjustment","start","end",
        "limit","sort"
    }

    require(
        set(params) in (
            required,
            required|{"page_token"}
        ),
        "Unexpected request parameters"
    )

    expected={
        "symbols":"AAPL,NVDA",
        "timeframe":"5Min",
        "feed":"iex",
        "adjustment":"raw",
        "limit":10000,
        "sort":"asc"
    }

    for key,value in expected.items():

        require(
            params[key]==value,
            "Unauthorized parameter: "+key
        )

    start=datetime.fromisoformat(params["start"])
    end=datetime.fromisoformat(params["end"])

    require(
        start.utcoffset()==timedelta(0)
        and end.utcoffset()==timedelta(0),
        "UTC timestamps required"
    )

    local_start=start.astimezone(EASTERN)
    local_end=end.astimezone(EASTERN)

    day=local_start.date().isoformat()

    require(
        day in allowed_dates,
        "Unauthorized session date"
    )

    require(
        local_end.date()==local_start.date()
        and local_start.strftime("%H:%M:%S")=="09:30:00"
        and local_end.strftime("%H:%M:%S")=="15:55:00"
        and not start.microsecond
        and not end.microsecond,
        "Unauthorized session boundaries"
    )

    if "page_token" in params:

        token=params["page_token"]

        require(
            isinstance(token,str)
            and bool(token)
            and len(token)<=8192,
            "Invalid pagination token"
        )

    return day


class ReadonlyTransport:

    def __init__(
        self,
        allowed_dates,
        not_before,
        enabled=False,
        connection_factory=None
    ):

        require(
            isinstance(not_before,datetime)
            and not_before.utcoffset() is not None,
            "Timezone-aware completion boundary required"
        )

        self.allowed_dates=frozenset(allowed_dates)

        self.not_before=not_before

        self.enabled=enabled is True

        self.connection_factory=(
            connection_factory
            or http.client.HTTPSConnection
        )

    def __call__(self,endpoint,params):

        require(
            self.enabled,
            "Transport remains sealed"
        )

        require(
            datetime.now(timezone.utc)>=self.not_before,
            "Cohort completion boundary not reached"
        )

        validate_request(
            endpoint,params,self.allowed_dates
        )

        key=os.environ.get("APCA_API_KEY_ID")

        secret=os.environ.get("APCA_API_SECRET_KEY")

        require(
            bool(key) and bool(secret),
            "Market data credentials unavailable"
        )

        headers={
            "APCA-API-KEY-ID":key,
            "APCA-API-SECRET-KEY":secret,
            "Accept":"application/json",
            "Accept-Encoding":"identity"
        }

        context=ssl.create_default_context()

        connection=self.connection_factory(
            HOST,
            port=443,
            timeout=30,
            context=context
        )

        try:

            connection.request(
                "GET",
                PATH+"?"+urlencode(params),
                headers=headers
            )

            response=connection.getresponse()

            require(
                response.status==200,
                "Market data HTTP request unsuccessful"
            )

            body=response.read(
                MAX_RESPONSE_BYTES+1
            )

            require(
                len(body)<=MAX_RESPONSE_BYTES,
                "Market response exceeds size limit"
            )

            return response.status,body

        finally:

            connection.close()

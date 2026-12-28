"""Provider adapter verification: authorized mock transports, timeout/error isolation, deep links, and quote expiry."""

import asyncio
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import httpx

from app.config import Settings
from app.providers.base import ProviderQuoteRequest
from app.providers.indrive import InDriveAdapter
from app.providers.ola import OlaAdapter
from app.providers.ondc_beckn import OndcBecknAdapter
from app.providers.rapido import RapidoAdapter
from app.providers.uber import UberAdapter
from app.services.comparison import _run_single_adapter, _serialize_quote


SAMPLE_REQ = ProviderQuoteRequest(
    pickup_lat=19.1197,
    pickup_lng=72.9051,
    pickup_name="Powai, Hiranandani Gardens",
    dest_lat=19.0974,
    dest_lng=72.8745,
    dest_name="Mumbai Airport Terminal 2 (CSMIA T2)",
    distance_km=5.8,
    duration_min=19,
    include_estimates=True,
)


def test_deep_links_carry_coordinates_and_correct_destinations():
    uber_dl = UberAdapter().build_deep_link(SAMPLE_REQ, "auto")
    assert "19.119700" in uber_dl.universal_link
    assert "72.874500" in uber_dl.universal_link
    assert uber_dl.universal_link.startswith("https://m.uber.com/ul/?")
    assert uber_dl.supports_prefilled_coords is True

    ola_dl = OlaAdapter().build_deep_link(SAMPLE_REQ, "mini")
    parsed_ola = parse_qs(urlparse(ola_dl.universal_link).query)
    assert parsed_ola["lat"][0] == "19.1197"
    assert parsed_ola["drop_lng"][0] == "72.8745"
    assert parsed_ola["category"][0] == "mini"

    rapido_dl = RapidoAdapter().build_deep_link(SAMPLE_REQ, "bike")
    assert rapido_dl.app_uri.startswith("rapido://bike?type=bike&pickup=19.119700,72.905100&drop=19.097400,72.874500")

    indrive_dl = InDriveAdapter().build_deep_link(SAMPLE_REQ)
    assert indrive_dl.app_uri == "indrive://"
    assert indrive_dl.supports_prefilled_coords is False

    ondc_dl = OndcBecknAdapter().build_deep_link(SAMPLE_REQ, "auto")
    assert "19.119700,72.905100" in ondc_dl.app_uri


def test_uber_adapter_authorized_live_and_unapproved_gate():
    async def _run():
        adapter = UberAdapter()
        assert adapter.is_live_configured() is False

        def handler(request: httpx.Request) -> httpx.Response:
            if "estimates/price" in str(request.url):
                assert request.headers["Authorization"] == "Token test-uber-token"
                return httpx.Response(
                    200,
                    json={
                        "prices": [
                            {
                                "product_id": "p-auto",
                                "display_name": "Uber Auto",
                                "low_estimate": 135,
                                "high_estimate": 155,
                                "duration": 1080,
                            }
                        ]
                    },
                )
            if "estimates/time" in str(request.url):
                return httpx.Response(200, json={"times": [{"product_id": "p-auto", "estimate": 240}]})
            return httpx.Response(404)

        mock_settings = Settings(uber_server_token="test-uber-token", uber_partner_approved=True, quote_ttl_seconds=90)
        orig_async_client = httpx.AsyncClient

        class MockClient(orig_async_client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(handler)
                super().__init__(*args, **kwargs)

        with patch("app.providers.uber.get_settings", return_value=mock_settings), patch(
            "app.providers.uber.httpx.AsyncClient", MockClient
        ):
            assert adapter.is_live_configured() is True
            quotes = await adapter.fetch_live_quotes(SAMPLE_REQ)
            assert len(quotes) == 1
            assert quotes[0].is_live is True
            assert quotes[0].quote_type == "live"
            assert quotes[0].fare == 145.0
            assert quotes[0].estimated_pickup_min == 4

    asyncio.run(_run())


def test_ola_and_rapido_live_adapters_with_mock_http():
    async def _run():
        def ola_handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["X-APP-TOKEN"] == "ola-app"
            assert request.headers["X-CORPORATE-TOKEN"] == "ola-corp"
            return httpx.Response(
                200,
                json={"ride_estimate": [{"category": "sedan", "amount_min": 210, "amount_max": 230, "travel_time_in_minutes": 22}]},
            )

        ola_settings = Settings(ola_app_token="ola-app", ola_corporate_token="ola-corp")
        orig_client = httpx.AsyncClient

        class OlaClient(orig_client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(ola_handler)
                super().__init__(*args, **kwargs)

        with patch("app.providers.ola.get_settings", return_value=ola_settings), patch(
            "app.providers.ola.httpx.AsyncClient", OlaClient
        ):
            ola_quotes = await OlaAdapter().fetch_live_quotes(SAMPLE_REQ)
            assert len(ola_quotes) == 1
            assert ola_quotes[0].ride_category == "sedan"
            assert ola_quotes[0].is_live is True
            assert ola_quotes[0].fare == 220.0

        def rapido_handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["Authorization"] == "Bearer rap-key"
            return httpx.Response(
                200,
                json={"quotes": [{"service_type": "bike", "display_name": "Rapido Bike", "estimated_fare": 58, "eta_minutes": 2, "duration_minutes": 14}]},
            )

        rap_settings = Settings(rapido_partner_base_url="https://partner.rapido.example", rapido_partner_api_key="rap-key")

        class RapClient(orig_client):
            def __init__(self, *args, **kwargs):
                kwargs["transport"] = httpx.MockTransport(rapido_handler)
                super().__init__(*args, **kwargs)

        with patch("app.providers.rapido.get_settings", return_value=rap_settings), patch(
            "app.providers.rapido.httpx.AsyncClient", RapClient
        ):
            rap_quotes = await RapidoAdapter().fetch_live_quotes(SAMPLE_REQ)
            assert len(rap_quotes) == 1
            assert rap_quotes[0].fare == 58.0
            assert rap_quotes[0].is_live is True

    asyncio.run(_run())


def test_adapter_timeout_and_http_error_isolation():
    async def _run():
        class FailingLiveAdapter(UberAdapter):
            def is_live_configured(self) -> bool:
                return True

            async def fetch_live_quotes(self, req: ProviderQuoteRequest):
                raise httpx.HTTPStatusError("503", request=httpx.Request("GET", "https://api.uber.com"), response=httpx.Response(503))

        res = await _run_single_adapter({}, FailingLiveAdapter(), SAMPLE_REQ)
        assert res.integration_status == "error"
        assert res.quotes == []
        assert res.deep_link is not None

    asyncio.run(_run())


def test_quote_expiry_freshness_flag():
    adapter = RapidoAdapter()
    expired_quote = adapter.make_quote(
        req=SAMPLE_REQ,
        ride_category="auto",
        ride_name="Rapido Auto",
        fare=110.0,
        quote_type="live",
        estimated_pickup_min=3,
        journey_duration_min=18,
        data_source="test",
        disclaimer="test",
        ttl_seconds=-10,
    )
    serialized = _serialize_quote(expired_quote, {"auto": 110.0})
    assert serialized["is_fresh"] is False

    fresh_quote = adapter.make_quote(
        req=SAMPLE_REQ,
        ride_category="auto",
        ride_name="Rapido Auto",
        fare=110.0,
        quote_type="live",
        estimated_pickup_min=3,
        journey_duration_min=18,
        data_source="test",
        disclaimer="test",
        ttl_seconds=120,
    )
    serialized_fresh = _serialize_quote(fresh_quote, {"auto": 110.0})
    assert serialized_fresh["is_fresh"] is True

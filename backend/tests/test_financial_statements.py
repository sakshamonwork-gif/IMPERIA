"""Comprehensive tests for FinancialStatementService, normalization, caching, and downstream specialist agents."""

from __future__ import annotations

import os
from unittest.mock import patch, MagicMock
import pytest
from pathlib import Path

from tradingagents.services.financial_statement_service import FinancialStatementService, FinancialField, DataQuality
from tradingagents.providers.sec_edgar import normalize_companyfacts_to_snapshot_fields
from tradingagents.infra.cache.sqlite import SQLiteCache
from tradingagents.services.compare_service import CompareService
from tradingagents.core.agents.impl import fundamentals_agent, valuation_agent, risk_agent


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


# ==============================================================================
# 1. SEC Facts Normalization Mapping
# ==============================================================================

def test_sec_facts_normalization():
    mock_facts = {
        "entityName": "Mock Company Inc.",
        "ticker": "MCK",
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [
                            {"val": 5000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "GrossProfit": {
                    "units": {
                        "USD": [
                            {"val": 2000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "OperatingIncomeLoss": {
                    "units": {
                        "USD": [
                            {"val": 1000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "NetIncomeLoss": {
                    "units": {
                        "USD": [
                            {"val": 800000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "EarningsPerShareDiluted": {
                    "units": {
                        "USD/shares": [
                            {"val": 4.5, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "Assets": {
                    "units": {
                        "USD": [
                            {"val": 10000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "AssetsCurrent": {
                    "units": {
                        "USD": [
                            {"val": 3000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "Liabilities": {
                    "units": {
                        "USD": [
                            {"val": 4000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "LiabilitiesCurrent": {
                    "units": {
                        "USD": [
                            {"val": 2000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "CashAndCashEquivalentsAtCarryingValue": {
                    "units": {
                        "USD": [
                            {"val": 1200000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "LongTermDebt": {
                    "units": {
                        "USD": [
                            {"val": 1500000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "StockholdersEquity": {
                    "units": {
                        "USD": [
                            {"val": 6000000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "NetCashProvidedByUsedInOperatingActivities": {
                    "units": {
                        "USD": [
                            {"val": 1100000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                },
                "PaymentsToAcquirePropertyPlantAndEquipment": {
                    "units": {
                        "USD": [
                            {"val": 300000.0, "fy": 2024, "fp": "FY", "form": "10-K", "end": "2024-12-31"}
                        ]
                    }
                }
            }
        }
    }

    normalized = normalize_companyfacts_to_snapshot_fields("0001234567", mock_facts)
    assert normalized is not None
    assert normalized["company_name"] == "Mock Company Inc."
    
    statements = normalized["statements"]
    assert "income_statement" in statements
    assert "balance_sheet" in statements
    assert "cash_flow" in statements

    annual_inc = statements["income_statement"]["annual"]
    assert len(annual_inc) == 1
    assert annual_inc[0]["revenue"] == 5000000.0
    assert annual_inc[0]["eps"] == 4.5

    annual_bal = statements["balance_sheet"]["annual"]
    assert len(annual_bal) == 1
    assert annual_bal[0]["assets"] == 10000000.0
    assert annual_bal[0]["shareholders_equity"] == 6000000.0

    annual_cf = statements["cash_flow"]["annual"]
    assert len(annual_cf) == 1
    assert annual_cf[0]["operating_cash_flow"] == 1100000.0
    assert annual_cf[0]["capital_expenditure"] == 300000.0
    assert annual_cf[0]["free_cash_flow"] == 800000.0  # calculated FCF

    metrics = normalized["latest_metrics"]
    assert "revenue" in metrics
    assert metrics["revenue"]["value"] == 5000000.0
    assert metrics["revenue"]["provider"] == "SEC_EDGAR"
    assert metrics["free_cash_flow"]["value"] == 800000.0


# ==============================================================================
# 2. FMP/AV/EODHD/yfinance Normalization
# ==============================================================================

def test_fmp_normalization():
    service = FinancialStatementService()
    mock_fmp_data = {
        "income_statement": {
            "annual": [{
                "date": "2024-12-31",
                "calendarYear": "2024",
                "period": "FY",
                "revenue": 10000.0,
                "grossProfit": 4000.0,
                "operatingIncome": 2000.0,
                "netIncome": 1500.0,
                "eps": 1.5,
            }],
            "quarterly": []
        },
        "balance_sheet": {
            "annual": [{
                "date": "2024-12-31",
                "calendarYear": "2024",
                "period": "FY",
                "totalAssets": 50000.0,
                "totalCurrentAssets": 20000.0,
                "totalLiabilities": 30000.0,
                "totalCurrentLiabilities": 10000.0,
                "cashAndCashEquivalents": 5000.0,
                "totalDebt": 12000.0,
                "totalStockholdersEquity": 20000.0,
            }],
            "quarterly": []
        },
        "cash_flow": {
            "annual": [{
                "date": "2024-12-31",
                "calendarYear": "2024",
                "period": "FY",
                "netCashProvidedByOperatingActivities": 2500.0,
                "capitalExpenditure": 500.0,
                "freeCashFlow": 2000.0,
            }],
            "quarterly": []
        },
        "ratios": [{
            "date": "2024-12-31",
            "priceEarningsRatio": 15.0,
            "priceToBookRatio": 2.0,
            "priceToSalesRatio": 3.0,
            "priceEarningsToGrowthRatio": 1.1,
            "returnOnEquity": 0.075,
            "returnOnAssets": 0.03,
            "grossProfitMargin": 0.40,
            "operatingProfitMargin": 0.20,
            "netProfitMargin": 0.15,
            "currentRatio": 2.0,
        }],
        "metrics": [{
            "date": "2024-12-31",
            "debtToEquity": 0.6,
            "revenuePerShare": 10.0,
            "enterpriseValueOverEBITDA": 8.5,
        }],
        "growth": [],
        "enterprise": [],
        "profile": {"companyName": "FMP Company"},
    }

    norm = service._normalize_fmp(mock_fmp_data)
    assert norm["company_name"] == "FMP Company"
    assert norm["statements"]["income_statement"]["annual"][0]["revenue"] == 10000.0
    assert norm["latest_metrics"]["pe_ratio"]["value"] == 15.0
    assert norm["latest_metrics"]["debt_to_equity"]["value"] == 0.6
    assert norm["latest_metrics"]["free_cash_flow"]["value"] == 2000.0


def test_alpha_normalization():
    service = FinancialStatementService()
    mock_alpha_data = {
        "income": {
            "annualReports": [{
                "fiscalDateEnding": "2024-12-31",
                "totalRevenue": "12000",
                "grossProfit": "5000",
                "operatingIncome": "2500",
                "netIncome": "1800",
            }]
        },
        "balance": {
            "annualReports": [{
                "fiscalDateEnding": "2024-12-31",
                "totalAssets": "60000",
                "totalCurrentAssets": "22000",
                "totalLiabilities": "35000",
                "totalCurrentLiabilities": "12000",
                "cashAndCashEquivalentsAtCarryingValue": "6000",
                "longTermDebt": "10000",
                "shortTermDebt": "2000",
                "totalShareholderEquity": "25000",
            }]
        },
        "cash": {
            "annualReports": [{
                "fiscalDateEnding": "2024-12-31",
                "operatingCashflow": "3000",
                "capitalExpenditures": "800",
            }]
        },
        "overview": {
            "Name": "Alpha Company",
            "PERatio": "18.0",
            "PriceToBookRatio": "2.5",
            "PriceToSalesRatioTTM": "3.5",
            "PEGRatio": "1.2",
            "ReturnOnEquityTTM": "0.08",
            "ReturnOnAssetsTTM": "0.04",
            "GrossProfitMarginTTM": "0.41",
            "OperatingMarginTTM": "0.21",
            "ProfitMargin": "0.16",
            "DividendYield": "0.015",
            "RevenuePerShareTTM": "12.0",
            "EVToEBITDA": "9.5",
        },
        "earnings": {
            "annualEarnings": [{
                "fiscalDateEnding": "2024-12-31",
                "reportedEPS": "1.8",
            }]
        }
    }

    norm = service._normalize_alpha(mock_alpha_data)
    assert norm["company_name"] == "Alpha Company"
    assert norm["statements"]["income_statement"]["annual"][0]["revenue"] == 12000.0
    assert norm["statements"]["income_statement"]["annual"][0]["eps"] == 1.8
    assert norm["latest_metrics"]["pe_ratio"]["value"] == 18.0
    assert norm["latest_metrics"]["free_cash_flow"]["value"] == 2200.0


def test_eodhd_normalization():
    service = FinancialStatementService()
    mock_eodhd_data = {
        "financials": {
            "Income_Statement": {
                "yearly": {
                    "2024-12-31": {
                        "totalRevenue": "15000",
                        "grossProfit": "6000",
                        "operatingIncome": "3000",
                        "netIncome": "2000",
                        "commonStockSharesOutstanding": "1000",
                    }
                }
            },
            "Balance_Sheet": {
                "yearly": {
                    "2024-12-31": {
                        "totalAssets": "70000",
                        "totalCurrentAssets": "25000",
                        "totalLiabilities": "40000",
                        "totalCurrentLiabilities": "15000",
                        "cash": "7000",
                        "longTermDebt": "15000",
                        "shortTermDebt": "3000",
                        "totalStockholderEquity": "30000",
                    }
                }
            },
            "Cash_Flow": {
                "yearly": {
                    "2024-12-31": {
                        "totalCashFromOperatingActivities": "3500",
                        "capitalExpenditures": "1000",
                    }
                }
            }
        },
        "fundamentals": {
            "pe_ratio": 22.0,
            "pb_ratio": 3.0,
            "ps_ratio": 4.0,
            "roe": 0.09,
            "roa": 0.05,
            "profit_margin": 0.17,
            "operating_margin": 0.22,
            "ev_ebitda": 10.5,
            "eps": 2.0,
        }
    }

    norm = service._normalize_eodhd(mock_eodhd_data)
    assert norm["statements"]["income_statement"]["annual"][0]["revenue"] == 15000.0
    assert norm["statements"]["income_statement"]["annual"][0]["eps"] == 2.0
    assert norm["latest_metrics"]["pe_ratio"]["value"] == 22.0
    assert norm["latest_metrics"]["free_cash_flow"]["value"] == 2500.0


def test_yf_normalization():
    service = FinancialStatementService()
    mock_yf_data = {
        "info": {
            "trailingPE": 25.0,
            "priceToBook": 3.5,
            "priceToSalesTrailing12Months": 4.5,
            "pegRatio": 1.5,
            "returnOnEquity": 0.10,
            "returnOnAssets": 0.06,
            "grossMargins": 0.42,
            "operatingMargins": 0.22,
            "profitMargins": 0.18,
            "debtToEquity": 0.8,
            "currentRatio": 1.8,
            "dividendYield": 0.02,
            "revenuePerShare": 15.0,
            "enterpriseToEbitda": 11.5,
        },
        "income_annual": {
            "Total Revenue": {"2024-12-31 00:00:00": 18000.0},
            "Gross Profit": {"2024-12-31 00:00:00": 7500.0},
            "Operating Income": {"2024-12-31 00:00:00": 4000.0},
            "Net Income": {"2024-12-31 00:00:00": 3000.0},
            "Diluted EPS": {"2024-12-31 00:00:00": 3.0},
        },
        "income_quarterly": {},
        "balance_annual": {
            "Total Assets": {"2024-12-31 00:00:00": 80000.0},
            "Current Assets": {"2024-12-31 00:00:00": 30000.0},
            "Total Liabilities": {"2024-12-31 00:00:00": 45000.0},
            "Current Liabilities": {"2024-12-31 00:00:00": 20000.0},
            "Cash And Cash Equivalents": {"2024-12-31 00:00:00": 8000.0},
            "Total Debt": {"2024-12-31 00:00:00": 16000.0},
            "Stockholders Equity": {"2024-12-31 00:00:00": 35000.0},
        },
        "balance_quarterly": {},
        "cash_annual": {
            "Operating Cash Flow": {"2024-12-31 00:00:00": 4000.0},
            "Capital Expenditure": {"2024-12-31 00:00:00": -1200.0},
        },
        "cash_quarterly": {},
    }

    norm = service._normalize_yf(mock_yf_data)
    assert norm["statements"]["income_statement"]["annual"][0]["revenue"] == 18000.0
    assert norm["latest_metrics"]["pe_ratio"]["value"] == 25.0
    # capital expenditure is negative in yf, so op_cash - capex = op_cash - (-capex) = op_cash + capex = 4000 - 1200 = 2800
    assert norm["statements"]["cash_flow"]["annual"][0]["free_cash_flow"] == 2800.0


# ==============================================================================
# 3. Central Cache & Failure Caching
# ==============================================================================

def test_caching_and_failures(tmp_path):
    cache_db = tmp_path / "test_cache.db"
    cache = SQLiteCache(db_path=cache_db)

    # Verify initial misses
    assert cache.get("namespace", "key") is None

    # Test cache set and hit
    data = {"some": "data"}
    cache.set("namespace", "key", data, ttl_seconds=60)
    assert cache.get("namespace", "key") == data

    # Instantiate financial service and override cache
    service = FinancialStatementService()
    service.cache = cache

    # Mock SEC provider functions
    with patch("tradingagents.providers.sec_edgar.resolve_ticker_to_cik", return_value="0001234567"), \
         patch("tradingagents.providers.sec_edgar.get_companyfacts", return_value=None):
        res = service._fetch_sec("MOCKTICK")
        assert res is None

        # Failures cache should have recorded this
        assert cache.get("provider_failures", "sec_statements_MOCKTICK") is True

    # Check that failure cache suppresses future calls
    with patch("tradingagents.providers.sec_edgar.resolve_ticker_to_cik", return_value="0001234567"), \
         patch("tradingagents.providers.sec_edgar.get_companyfacts") as mock_facts:
        res = service._fetch_sec("MOCKTICK")
        assert res is None
        # It shouldn't call get_companyfacts because it's failure cached
        mock_facts.assert_not_called()


# ==============================================================================
# 4. CompareService Integration
# ==============================================================================

def test_compare_service_integration():
    mock_quote = {"price": 100.0, "change_pct": 1.5, "warnings": []}
    mock_profile = {"name": "Mock AAPL", "sector": "Tech", "industry": "Phones"}
    mock_fundamentals = {
        "pe_ratio": 20.0,
        "market_cap": 1000000.0,
        "revenue_growth": 0.1,
        "debt_to_equity": 0.5,
        "warnings": [],
    }
    mock_news = {"news": []}

    with patch("tradingagents.providers.market_data.get_quote", return_value=mock_quote), \
         patch("tradingagents.providers.market_data.get_profile", return_value=mock_profile), \
         patch("tradingagents.providers.fundamentals.get_fundamentals", return_value=mock_fundamentals), \
         patch("tradingagents.providers.news.get_news", return_value=mock_news):
        
        svc = CompareService()
        result = svc.compare(["AAPL"])

    assert "AAPL" in result["tickers"]
    rows = result["comparisons"]
    
    # Locate PE row
    pe_row = next((r for r in rows if r["dimension"] == "P/E ratio"), None)
    assert pe_row is not None
    assert pe_row["values"]["AAPL"] == "20.0"

    # Locate Market Cap row
    mc_row = next((r for r in rows if r["dimension"] == "Market cap"), None)
    assert mc_row is not None
    assert mc_row["values"]["AAPL"] == "$1.00M"


# ==============================================================================
# 5. Specialist Agents Consumption
# ==============================================================================

def test_specialist_agents_on_new_snapshot():
    # Setup mock snapshot structure inside bundle
    bundle = {
        "ticker": "TEST",
        "company_name": "Test Company",
        "quote": {"price": 150.0},
        "metrics": {
            "fundamentals": {
                "pe_ratio": 25.0,
                "forward_pe": 20.0,
                "market_cap": 250000000000.0,
                "revenue": 50000000000.0,
                "profit_margin": 0.15,
                "revenue_growth": 0.12,
                "eps": 6.0,
                "debt_to_equity": 1.2,
                "current_ratio": 1.8,
                "statements": {
                    "income_statement": {
                        "annual": [
                            {"fiscal_year": 2023, "revenue": 45000000000.0, "net_income": 6000000000.0, "gross_profit": 18000000000.0, "eps": 5.4},
                            {"fiscal_year": 2024, "revenue": 50000000000.0, "net_income": 7500000000.0, "gross_profit": 20000000000.0, "eps": 6.0},
                        ],
                        "quarterly": [
                            {"fiscal_year": 2024, "fiscal_quarter": "Q3", "revenue": 12000000000.0, "net_income": 1800000000.0},
                            {"fiscal_year": 2024, "fiscal_quarter": "Q4", "revenue": 13000000000.0, "net_income": 2000000000.0},
                        ]
                    },
                    "cash_flow": {
                        "annual": [
                            {"fiscal_year": 2023, "operating_cash_flow": 8000000000.0, "capital_expenditure": 2000000000.0, "free_cash_flow": 6000000000.0},
                            {"fiscal_year": 2024, "operating_cash_flow": 9000000000.0, "capital_expenditure": 2500000000.0, "free_cash_flow": 6500000000.0},
                        ]
                    }
                },
                "data_quality": {
                    "overall": "excellent",
                    "providers_used": ["SEC_EDGAR", "FMP"],
                    "missing_fields": [],
                    "warnings": [],
                    "audit_notes": [],
                },
                "warnings": [],
            }
        },
        "citations": [
            {"id": "cit_test_fund", "citation_id": "cit_test_fund", "source_type": "fundamentals", "provider": "multi-provider", "title": "Test Fund", "url": "https://sec.gov", "ticker": "TEST"}
        ]
    }

    # 1. Run Fundamentals Agent
    fund_res = fundamentals_agent.run(bundle)
    assert fund_res["not_investment_advice"] is True
    assert "25.0x" in fund_res["summary"]
    # Check historical annual trends was populated
    assert any("FY2024:" in line for line in fund_res["annual_trends"])
    assert any("Q4 2024:" in line for line in fund_res["quarterly_trends"])

    # 2. Run Valuation Agent
    val_res = valuation_agent.run(bundle)
    assert val_res["not_investment_advice"] is True
    assert val_res["pe_ratio"] == 25.0
    assert val_res["forward_pe"] == 20.0
    # Check that a positive signal is recorded (PEG ratio is missing but we have forward PE < trailing PE)
    assert any("Forward P/E" in sig for sig in val_res["positive_signals"])

    # 3. Run Risk Agent
    upstream = {
        "fundamentals": fund_res,
        "valuation": val_res,
    }
    risk_res = risk_agent.run(bundle, upstream=upstream)
    assert risk_res["not_investment_advice"] is True
    # We should have low liquidity warning? Current ratio is 1.8 (moderate or low?)
    # Risk agent current ratio: < 1.0 (high/med), < 1.5 (low). 1.8 is fine, no warning.
    # What about free cash flow? It's positive, so no warning.
    # What about negatives from upstream? Let's check.
    assert isinstance(risk_res["top_3_risks"], list)

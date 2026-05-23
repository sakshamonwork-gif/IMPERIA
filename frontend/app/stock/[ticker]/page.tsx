"use client";

import { use, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import StockChart from "@/components/charts/StockChart";
import {
  getStockSummary,
  getStockNews,
  getStockFundamentals,
  getStockSentiment,
  getStockEarnings,
  getStockFilings,
} from "@/lib/api";
import type {
  StockSummary,
  NewsItem,
  FundamentalsData,
  SentimentData,
  EarningsData,
  FilingsData,
} from "@/lib/types";
import { fmtPrice, fmtPct, fmtMarketCap, fmtNumber, fmtDate, changeColor } from "@/lib/utils";

interface PageProps {
  params: Promise<{ ticker: string }>;
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-3">
      <h2 className="text-sm font-semibold text-zinc-400 uppercase tracking-wider">{title}</h2>
      {children}
    </div>
  );
}

export default function StockPage({ params }: PageProps) {
  const { ticker } = use(params);
  const router = useRouter();
  const [summary, setSummary] = useState<StockSummary | null>(null);
  const [news, setNews] = useState<NewsItem[]>([]);
  const [fundamentals, setFundamentals] = useState<FundamentalsData | null>(null);
  const [sentiment, setSentiment] = useState<SentimentData | null>(null);
  const [earnings, setEarnings] = useState<EarningsData | null>(null);
  const [filings, setFilings] = useState<FilingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ticker) return;
    setLoading(true);
    const t = ticker.toUpperCase();

    Promise.allSettled([
      getStockSummary(t).then(setSummary),
      getStockNews(t).then((r) => setNews(r.news ?? [])),
      getStockFundamentals(t).then(setFundamentals),
      getStockSentiment(t).then(setSentiment),
      getStockEarnings(t).then(setEarnings),
      getStockFilings(t).then(setFilings),
    ])
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Load failed"))
      .finally(() => setLoading(false));
  }, [ticker]);

  const t = ticker?.toUpperCase() ?? "";

  return (
    <div className="min-h-screen bg-zinc-950">
      {/* Nav */}
      <nav className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-14 flex items-center gap-3">
          <Link href="/" className="text-zinc-500 hover:text-zinc-200 text-sm">&#8592; Home</Link>
          <span className="text-zinc-700">/</span>
          <span className="text-sm font-semibold text-white">{t}</span>
        </div>
      </nav>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        {loading && (
          <div className="flex items-center gap-3 text-sm text-zinc-400">
            <span className="inline-block w-4 h-4 border-2 border-indigo-400/30 border-t-indigo-400 rounded-full animate-spin" />
            Loading {t}...
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-red-900 bg-red-950/30 p-4 text-sm text-red-400">
            &#9888; {error}
          </div>
        )}

        {/* Company header */}
        {summary && (
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h1 className="text-2xl font-bold text-white">{t}</h1>
              {summary.company_name && (
                <p className="text-zinc-400 text-sm mt-0.5">{summary.company_name}</p>
              )}
              <div className="flex flex-wrap gap-2 mt-2">
                {summary.exchange && (
                  <span className="text-xs text-zinc-500 bg-zinc-800 rounded px-2 py-0.5">{summary.exchange}</span>
                )}
                {summary.sector && (
                  <span className="text-xs text-zinc-500 bg-zinc-800 rounded px-2 py-0.5">{summary.sector}</span>
                )}
              </div>
            </div>
            <div className="text-right">
              {summary.price != null && (
                <p className="text-2xl font-bold text-white">{fmtPrice(summary.price)}</p>
              )}
              {summary.change_pct != null && (
                <p className={`text-sm font-medium ${changeColor(summary.change_pct)}`}>
                  {fmtPct(summary.change_pct)} today
                </p>
              )}
              {summary.market_cap != null && (
                <p className="text-xs text-zinc-500 mt-1">Mkt cap {fmtMarketCap(summary.market_cap)}</p>
              )}
            </div>
          </div>
        )}

        {/* Chart */}
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5">
          <StockChart ticker={t} />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* News */}
          <Section title="News">
            {(() => {
              const validNews = news.filter((item) => (item.headline || item.title || "").trim().length > 0);
              if (validNews.length === 0) {
                return <p className="text-xs text-zinc-500">No recent article headlines available from configured providers.</p>;
              }
              return (
                <ul className="space-y-3">
                  {validNews.slice(0, 8).map((item, i) => {
                    const headlineText = item.headline || item.title || "Market news";
                    return (
                      <li key={i} className="space-y-0.5">
                        {item.url ? (
                          <a
                            href={item.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-sm text-zinc-200 hover:text-white line-clamp-2 leading-snug"
                          >
                            {headlineText}
                          </a>
                        ) : (
                          <p className="text-sm text-zinc-200 line-clamp-2 leading-snug">{headlineText}</p>
                        )}
                        <div className="flex items-center gap-2 text-xs text-zinc-600">
                          {item.source && <span>{item.source}</span>}
                          {item.published_at && <span>{fmtDate(item.published_at)}</span>}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              );
            })()}
          </Section>

          {/* Fundamentals */}
          <Section title="Fundamentals">
            {!fundamentals ? (
              <p className="text-xs text-zinc-600">Loading...</p>
            ) : (() => {
              const hasFundamentalsData = [
                fundamentals.revenue,
                fundamentals.net_income,
                fundamentals.eps,
                fundamentals.pe_ratio,
                fundamentals.pb_ratio,
                fundamentals.debt_to_equity,
                fundamentals.roe,
                fundamentals.gross_margin,
              ].some((val) => val != null);

              if (!hasFundamentalsData) {
                return <p className="text-xs text-zinc-500">Fundamentals unavailable from configured providers.</p>;
              }

              return (
                <dl className="grid grid-cols-2 gap-x-4 gap-y-2">
                  {[
                    ["Revenue", fundamentals.revenue != null ? fmtMarketCap(fundamentals.revenue) : "--"],
                    ["Net Income", fundamentals.net_income != null ? fmtMarketCap(fundamentals.net_income) : "--"],
                    ["EPS", fundamentals.eps != null ? `$${fmtNumber(fundamentals.eps)}` : "--"],
                    ["P/E Ratio", fundamentals.pe_ratio != null ? fmtNumber(fundamentals.pe_ratio) : "--"],
                    ["P/B Ratio", fundamentals.pb_ratio != null ? fmtNumber(fundamentals.pb_ratio) : "--"],
                    ["D/E Ratio", fundamentals.debt_to_equity != null ? fmtNumber(fundamentals.debt_to_equity) : "--"],
                    ["ROE", fundamentals.roe != null ? fmtPct(fundamentals.roe * 100) : "--"],
                    ["Gross Margin", fundamentals.gross_margin != null ? fmtPct(fundamentals.gross_margin * 100) : "--"],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <dt className="text-xs text-zinc-500">{label}</dt>
                      <dd className="text-sm text-zinc-200 font-medium">{value}</dd>
                    </div>
                  ))}
                </dl>
              );
            })()}
          </Section>

          {/* Sentiment */}
          <Section title="Sentiment">
            {!sentiment ? (
              <p className="text-xs text-zinc-600">Loading...</p>
            ) : (() => {
              const hasSentimentData = [
                sentiment.overall_score,
                sentiment.news_score,
                sentiment.social_score,
                sentiment.analyst_score,
              ].some((val) => val != null);

              if (!hasSentimentData) {
                return <p className="text-xs text-zinc-500">Sentiment data unavailable from configured providers.</p>;
              }

              return (
                <dl className="grid grid-cols-2 gap-x-4 gap-y-2">
                  {[
                    ["Overall", sentiment.overall_score],
                    ["News", sentiment.news_score],
                    ["Social", sentiment.social_score],
                    ["Analyst", sentiment.analyst_score],
                  ].map(([label, value]) => (
                    <div key={String(label)}>
                      <dt className="text-xs text-zinc-500">{label}</dt>
                      <dd className="text-sm text-zinc-200 font-medium">
                        {value != null ? fmtNumber(value as number) : "--"}
                      </dd>
                    </div>
                  ))}
                </dl>
              );
            })()}
          </Section>

          {/* Earnings */}
          <Section title="Earnings">
            {!earnings ? (
              <p className="text-xs text-zinc-600">Loading...</p>
            ) : (() => {
              const hasEarningsData = !!(
                earnings.next_earnings_date ||
                (earnings.history && earnings.history.length > 0)
              );

              if (!hasEarningsData) {
                return <p className="text-xs text-zinc-500">Earnings data unavailable from configured providers.</p>;
              }

              return (
                <div className="space-y-2">
                  {earnings.next_earnings_date && (
                    <div>
                      <p className="text-xs text-zinc-500">Next earnings</p>
                      <p className="text-sm font-medium text-zinc-200">
                        {fmtDate(earnings.next_earnings_date)}
                      </p>
                    </div>
                  )}
                  {earnings.history && earnings.history.length > 0 && (
                    <div>
                      <p className="text-xs text-zinc-500 mb-1.5">Recent EPS history</p>
                      <ul className="space-y-1">
                        {earnings.history.slice(0, 4).map((h, i) => (
                          <li key={i} className="flex items-center justify-between text-xs">
                            <span className="text-zinc-400">{h.period}</span>
                            <div className="flex gap-3">
                              <span className="text-zinc-400">Est: {h.eps_estimate != null ? `$${fmtNumber(h.eps_estimate)}` : "--"}</span>
                              <span className="text-zinc-200">Act: {h.eps_actual != null ? `$${fmtNumber(h.eps_actual)}` : "--"}</span>
                            </div>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              );
            })()}
          </Section>

          {/* Filings */}
          <Section title="SEC Filings">
            {!filings ? (
              <p className="text-xs text-zinc-600">Loading...</p>
            ) : !filings.filings?.length ? (
              <p className="text-xs text-zinc-600">No filings available.</p>
            ) : (
              <ul className="space-y-2">
                {filings.filings.slice(0, 6).map((f, i) => (
                  <li key={i} className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-xs font-medium text-zinc-300">{f.type}</span>
                      {f.description && (
                        <p className="text-xs text-zinc-500 mt-0.5">{f.description}</p>
                      )}
                    </div>
                    <span className="text-xs text-zinc-600 shrink-0">{fmtDate(f.filed_at)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          {/* Warnings / missing data */}
          {(summary?.warnings?.length ?? 0) > 0 && (
            <Section title="Data warnings">
              <ul className="space-y-1">
                {summary!.warnings!.map((w, i) => (
                  <li key={i} className="text-xs text-yellow-400">&#9888; {w}</li>
                ))}
              </ul>
            </Section>
          )}
        </div>

        {/* Action row */}
        <div className="flex flex-wrap gap-3 pt-2">
          <button
            onClick={() => router.push(`/research?ticker=${t}&q=Deep research on ${t}`)}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium
                       bg-indigo-600 text-white hover:bg-indigo-500 transition-colors"
          >
            <span>&#10024;</span> Run Deep Search on {t}
          </button>
          <button
            onClick={() => router.push(`/?q=Why is ${t} moving today?`)}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium
                       bg-zinc-800 text-zinc-300 border border-zinc-700 hover:bg-zinc-700 transition-colors"
          >
            Ask about {t}
          </button>
        </div>

        {/* Disclaimer */}
        <p className="text-xs text-zinc-700 pt-4 border-t border-zinc-800">
          &#9432; Not investment advice. Research only. Verify all data independently before making any financial decision.
        </p>
      </main>
    </div>
  );
}

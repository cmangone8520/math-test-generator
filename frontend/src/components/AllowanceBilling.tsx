/**
 * Weekly allowance billing management (admin-only).
 *
 * Shows auto-generated bills for each Monday–Sunday period, one per
 * student.  Supports:
 * - Pay / Undo pay with full audit trail
 * - Add / Subtract adjustments with optional notes
 * - Period navigation (previous/next week)
 * - "All History" toggle to view every bill ever created
 * - Expandable transaction history per bill
 */

import { useState, useEffect } from "react";
import {
  getBills,
  getBillsHistory,
  markBillPaid,
  markBillUnpaid,
  adjustBill,
  type AllowanceBillSummary,
} from "../api";
import {
  DollarSign,
  CheckCircle,
  Clock,
  Plus,
  Minus,
  ChevronDown,
  ChevronUp,
  Receipt,
  ArrowLeft,
  ArrowRight,
  History,
  Undo2,
} from "lucide-react";

interface AllowanceBillingProps {
  token: string;
}

export default function AllowanceBilling({ token }: AllowanceBillingProps) {
  const [data, setData] = useState<AllowanceBillSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expandedBill, setExpandedBill] = useState<number | null>(null);
  const [adjustingBill, setAdjustingBill] = useState<number | null>(null);
  const [adjustAmount, setAdjustAmount] = useState("");
  const [adjustNote, setAdjustNote] = useState("");
  const [adjustMode, setAdjustMode] = useState<"add" | "subtract">("add");
  const [showHistory, setShowHistory] = useState(false);
  const [periodOffset, setPeriodOffset] = useState(0);

  useEffect(() => {
    loadBills();
  }, [periodOffset, showHistory]); // eslint-disable-line react-hooks/exhaustive-deps

  const getOffsetPeriod = (offset: number): { start: string; end: string } => {
    const today = new Date();
    const day = today.getDay();
    const mondayOffset = day === 0 ? -6 : 1 - day;
    const monday = new Date(today);
    monday.setDate(today.getDate() + mondayOffset + offset * 7);
    const sunday = new Date(monday);
    sunday.setDate(monday.getDate() + 6);
    return {
      start: monday.toISOString().split("T")[0],
      end: sunday.toISOString().split("T")[0],
    };
  };

  const loadBills = async () => {
    setLoading(true);
    setError("");
    try {
      let result: AllowanceBillSummary;
      if (showHistory) {
        result = await getBillsHistory(token);
      } else {
        const period = getOffsetPeriod(periodOffset);
        result = await getBills(token, undefined, period.start, period.end);
      }
      setData(result);
    } catch {
      setError("Failed to load bills");
    } finally {
      setLoading(false);
    }
  };

  const handleMarkPaid = async (billId: number) => {
    try {
      await markBillPaid(token, billId);
      await loadBills();
    } catch {
      setError("Failed to mark bill as paid");
    }
  };

  const handleMarkUnpaid = async (billId: number) => {
    try {
      await markBillUnpaid(token, billId);
      await loadBills();
    } catch {
      setError("Failed to undo payment");
    }
  };

  const handleAdjust = async (billId: number) => {
    const amount = parseFloat(adjustAmount);
    if (isNaN(amount) || amount <= 0) {
      setError("Please enter a valid positive amount");
      return;
    }

    const finalAmount = adjustMode === "subtract" ? -amount : amount;

    try {
      await adjustBill(token, billId, finalAmount, adjustNote || undefined);
      setAdjustingBill(null);
      setAdjustAmount("");
      setAdjustNote("");
      setError("");
      await loadBills();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Adjustment failed");
    }
  };

  const formatCurrency = (amount: number) => `$${amount.toFixed(2)}`;

  const formatDate = (dateStr: string) => {
    return new Date(dateStr + "T00:00:00").toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
    });
  };

  const formatDateTime = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const currentPeriod = getOffsetPeriod(periodOffset);

  return (
    <div className="space-y-4">
      {/* Period navigation */}
      {!showHistory && (
        <div className="flex items-center justify-between bg-white rounded-xl border border-gray-200 p-4">
          <button
            onClick={() => setPeriodOffset(periodOffset - 1)}
            className="flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
          >
            <ArrowLeft size={14} />
            Previous
          </button>
          <div className="text-center">
            <div className="text-sm font-semibold text-gray-700">
              {formatDate(currentPeriod.start)} — {formatDate(currentPeriod.end)}
            </div>
            <div className="text-xs text-gray-400">
              {periodOffset === 0 ? "Current Week" : periodOffset === -1 ? "Last Week" : `${Math.abs(periodOffset)} weeks ${periodOffset < 0 ? "ago" : "ahead"}`}
            </div>
          </div>
          <button
            onClick={() => setPeriodOffset(periodOffset + 1)}
            disabled={periodOffset >= 0}
            className="flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
          >
            Next
            <ArrowRight size={14} />
          </button>
        </div>
      )}

      {/* Toggle history vs current */}
      <div className="flex gap-2">
        <button
          onClick={() => { setShowHistory(false); setPeriodOffset(0); }}
          className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
            !showHistory
              ? "bg-amber-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          <Receipt size={16} />
          Current Bills
        </button>
        <button
          onClick={() => setShowHistory(true)}
          className={`flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-lg transition-colors ${
            showHistory
              ? "bg-amber-600 text-white"
              : "bg-gray-100 text-gray-600 hover:bg-gray-200"
          }`}
        >
          <History size={16} />
          All History
        </button>
      </div>

      {/* Summary cards */}
      {data && (
        <div className="grid grid-cols-2 gap-4">
          <div className="bg-gradient-to-br from-red-50 to-orange-50 border border-red-200 rounded-xl p-4">
            <div className="flex items-center gap-2 text-red-600 mb-1">
              <Clock size={16} />
              <span className="text-xs font-semibold">Unpaid</span>
            </div>
            <div className="text-2xl font-bold text-red-700">
              {formatCurrency(data.total_unpaid)}
            </div>
          </div>
          <div className="bg-gradient-to-br from-green-50 to-emerald-50 border border-green-200 rounded-xl p-4">
            <div className="flex items-center gap-2 text-green-600 mb-1">
              <CheckCircle size={16} />
              <span className="text-xs font-semibold">Paid</span>
            </div>
            <div className="text-2xl font-bold text-green-700">
              {formatCurrency(data.total_paid)}
            </div>
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">
          {error}
          <button onClick={() => setError("")} className="ml-2 underline">dismiss</button>
        </div>
      )}

      {/* Bill list */}
      {loading ? (
        <div className="text-center py-8 text-gray-500">Loading bills...</div>
      ) : !data || data.bills.length === 0 ? (
        <div className="text-center py-8">
          <Receipt className="mx-auto mb-3 text-gray-300" size={40} />
          <p className="text-gray-500">No bills for this period</p>
          <p className="text-gray-400 text-sm mt-1">
            Bills are generated when students complete tests
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {data.bills.map((bill) => (
            <div
              key={bill.id}
              className={`border rounded-xl overflow-hidden transition-colors ${
                bill.paid
                  ? "border-green-200 bg-green-50/30"
                  : "border-gray-200 bg-white"
              }`}
            >
              {/* Bill summary row */}
              <div className="flex items-center justify-between p-4">
                <div
                  className="flex items-center gap-3 flex-1 cursor-pointer"
                  onClick={() => setExpandedBill(expandedBill === bill.id ? null : bill.id)}
                >
                  <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${
                    bill.paid ? "bg-green-100" : "bg-amber-100"
                  }`}>
                    {bill.paid ? (
                      <CheckCircle className="text-green-600" size={20} />
                    ) : (
                      <DollarSign className="text-amber-600" size={20} />
                    )}
                  </div>
                  <div>
                    <div className="font-semibold text-gray-800">
                      {bill.student_name}
                    </div>
                    <div className="text-xs text-gray-500">
                      {formatDate(bill.period_start)} — {formatDate(bill.period_end)}
                      {bill.paid && bill.paid_at && (
                        <span className="ml-2 text-green-600">
                          Paid {formatDateTime(bill.paid_at)}
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  {/* Amount */}
                  <div className="text-right mr-2">
                    <div className={`text-lg font-bold ${bill.paid ? "text-green-700" : "text-amber-700"}`}>
                      {formatCurrency(bill.total_due)}
                    </div>
                    {bill.adjustment !== 0 && (
                      <div className="text-xs text-gray-500">
                        Earned: {formatCurrency(bill.earned_amount)}
                        {bill.adjustment > 0 ? " +" : " "}
                        {formatCurrency(bill.adjustment)}
                      </div>
                    )}
                  </div>

                  {/* Action buttons */}
                  {!bill.paid ? (
                    <button
                      onClick={() => handleMarkPaid(bill.id)}
                      className="px-3 py-1.5 text-sm font-medium text-white bg-green-600 rounded-lg hover:bg-green-700 transition-colors"
                    >
                      Pay
                    </button>
                  ) : (
                    <button
                      onClick={() => handleMarkUnpaid(bill.id)}
                      className="flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-600 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
                      title="Undo payment"
                    >
                      <Undo2 size={14} />
                      Undo
                    </button>
                  )}

                  <button
                    onClick={() => {
                      setAdjustingBill(adjustingBill === bill.id ? null : bill.id);
                      setAdjustAmount("");
                      setAdjustNote("");
                      setAdjustMode("add");
                    }}
                    className="px-3 py-1.5 text-sm font-medium text-amber-600 bg-amber-50 rounded-lg hover:bg-amber-100 transition-colors"
                  >
                    Adjust
                  </button>

                  <button
                    onClick={() => setExpandedBill(expandedBill === bill.id ? null : bill.id)}
                    className="text-gray-400"
                  >
                    {expandedBill === bill.id ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
                  </button>
                </div>
              </div>

              {/* Adjust form */}
              {adjustingBill === bill.id && (
                <div className="border-t border-gray-200 bg-amber-50/50 p-4">
                  <div className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">
                    Adjust Amount
                  </div>
                  <div className="flex gap-2 mb-3">
                    <button
                      onClick={() => setAdjustMode("add")}
                      className={`flex items-center gap-1 px-3 py-1.5 text-sm font-medium rounded-lg transition-colors ${
                        adjustMode === "add"
                          ? "bg-green-600 text-white"
                          : "bg-gray-100 text-gray-600"
                      }`}
                    >
                      <Plus size={14} />
                      Add
                    </button>
                    <button
                      onClick={() => setAdjustMode("subtract")}
                      className={`flex items-center gap-1 px-3 py-1.5 text-sm font-medium rounded-lg transition-colors ${
                        adjustMode === "subtract"
                          ? "bg-red-600 text-white"
                          : "bg-gray-100 text-gray-600"
                      }`}
                    >
                      <Minus size={14} />
                      Subtract
                    </button>
                  </div>
                  <div className="flex gap-2">
                    <div className="relative flex-1">
                      <span className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400">$</span>
                      <input
                        type="number"
                        step="0.01"
                        min="0.01"
                        value={adjustAmount}
                        onChange={(e) => setAdjustAmount(e.target.value)}
                        placeholder="0.00"
                        className="w-full pl-7 pr-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-amber-500 text-sm"
                      />
                    </div>
                    <input
                      type="text"
                      value={adjustNote}
                      onChange={(e) => setAdjustNote(e.target.value)}
                      placeholder="Note (optional)"
                      className="flex-1 px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-amber-500 text-sm"
                    />
                    <button
                      onClick={() => handleAdjust(bill.id)}
                      className={`px-4 py-2 text-sm font-medium text-white rounded-lg transition-colors ${
                        adjustMode === "add"
                          ? "bg-green-600 hover:bg-green-700"
                          : "bg-red-600 hover:bg-red-700"
                      }`}
                    >
                      Apply
                    </button>
                    <button
                      onClick={() => setAdjustingBill(null)}
                      className="px-3 py-2 text-sm text-gray-500 hover:text-gray-700"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {/* Transaction history */}
              {expandedBill === bill.id && bill.transactions.length > 0 && (
                <div className="border-t border-gray-200 bg-gray-50 p-4">
                  <div className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-3">
                    Transaction History
                  </div>
                  <div className="space-y-2">
                    {bill.transactions.map((tx) => (
                      <div
                        key={tx.id}
                        className="flex items-center justify-between p-2.5 bg-white rounded-lg border border-gray-200 text-sm"
                      >
                        <div className="flex items-center gap-2">
                          <span className={`text-xs font-semibold px-1.5 py-0.5 rounded ${
                            tx.transaction_type === "payment"
                              ? "bg-green-100 text-green-700"
                              : tx.transaction_type === "add"
                              ? "bg-blue-100 text-blue-700"
                              : tx.transaction_type === "subtract"
                              ? "bg-red-100 text-red-700"
                              : "bg-gray-100 text-gray-700"
                          }`}>
                            {tx.transaction_type === "payment" ? "Payment" :
                             tx.transaction_type === "add" ? "Added" :
                             tx.transaction_type === "subtract" ? "Subtracted" :
                             tx.transaction_type === "undo_payment" ? "Reversed" :
                             tx.transaction_type}
                          </span>
                          <span className="text-gray-600">{tx.note}</span>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className={`font-semibold ${tx.amount >= 0 ? "text-green-700" : "text-red-700"}`}>
                            {tx.amount >= 0 ? "+" : ""}{formatCurrency(tx.amount)}
                          </span>
                          <span className="text-xs text-gray-400">
                            {formatDateTime(tx.created_at)}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Calendar, CreditCard, ExternalLink, FileSpreadsheet, Plus, Trash2, Users } from "lucide-react";
import { fetchWithTenant } from "@/lib/api-client";

interface AcademicEditorsProps {
  mode: "academics" | "events_leadership";
  fees: any[];
  examSchedules: any[];
  marksDistributions: any[];
  events: any[];
  leadership: any[];
  busy: boolean;
  setBusy: (b: boolean) => void;
  notify: (type: "ok" | "err", text: string) => void;
  onRefresh: () => Promise<void>;
}

export default function WebsiteAcademicEditors({
  mode,
  fees,
  examSchedules,
  marksDistributions,
  events,
  leadership,
  busy,
  setBusy,
  notify,
  onRefresh,
}: AcademicEditorsProps) {
  // Fee form
  const [feeForm, setFeeForm] = useState({
    academic_year: "2026-27",
    class_name: "",
    class_name_bn: "",
    admission_fee: "0",
    tuition_fee_monthly: "0",
    session_fee: "",
    exam_fee: "",
    waiver_summary: "",
    notes: "",
  });

  // Exam schedule form
  const [examForm, setExamForm] = useState({
    exam_name: "",
    exam_name_bn: "",
    term: "First Term",
    academic_year: "2026-27",
    class_name: "",
    subject_name: "",
    subject_name_bn: "",
    exam_date: "",
    start_time: "09:30 AM",
    end_time: "12:00 PM",
    room_number: "",
    syllabus_note: "",
  });

  // Marks distribution form
  const [marksForm, setMarksForm] = useState({
    class_name: "",
    subject_name: "",
    subject_name_bn: "",
    written_marks: "70",
    mcq_or_oral_marks: "20",
    practical_or_ca_marks: "10",
    total_marks: "100",
    pass_marks: "33",
    grading_notes: "",
  });

  // Event form
  const [eventForm, setEventForm] = useState({
    title: "",
    title_bn: "",
    category: "ACADEMIC",
    event_date: "",
    end_date: "",
    time_label: "",
    venue: "",
    venue_bn: "",
    description: "",
    description_bn: "",
    cover_image_url: "",
    is_featured: false,
  });

  // Leadership form
  const [leaderForm, setLeaderForm] = useState({
    full_name: "",
    full_name_bn: "",
    role_title: "",
    role_title_bn: "",
    category: "PRINCIPAL",
    qualification: "",
    photo_url: "",
    message: "",
    message_bn: "",
    email_public: "",
    is_featured_principal: true,
  });

  async function apiPatch(path: string, body: Record<string, unknown>, label: string) {
    setBusy(true);
    try {
      const res = await fetchWithTenant(path, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      const d = await res.json().catch(() => null);
      if (!res.ok) throw new Error(d?.detail || `Failed to update ${label}.`);
      notify("ok", `${label} updated and synced.`);
      await onRefresh();
    } catch (err: any) {
      notify("err", err?.message || `Failed to update ${label}.`);
    } finally {
      setBusy(false);
    }
  }

  async function apiCreate(path: string, body: Record<string, unknown>, reset: () => void, label: string) {
    setBusy(true);
    try {
      const res = await fetchWithTenant(path, {
        method: "POST",
        body: JSON.stringify(body),
      });
      const d = await res.json().catch(() => null);
      if (!res.ok) throw new Error(d?.detail || `Failed to save ${label}.`);
      reset();
      notify("ok", `${label} added and synced.`);
      await onRefresh();
    } catch (err: any) {
      notify("err", err?.message || `Failed to save ${label}.`);
    } finally {
      setBusy(false);
    }
  }

  async function apiDelete(path: string, label: string) {
    setBusy(true);
    try {
      const res = await fetchWithTenant(path, { method: "DELETE" });
      if (!res.ok) throw new Error(`Failed to delete ${label}.`);
      notify("ok", `${label} deleted and synced.`);
      await onRefresh();
    } catch (err: any) {
      notify("err", err?.message || `Delete failed.`);
    } finally {
      setBusy(false);
    }
  }

  if (mode === "academics") {
    return (
      <div className="space-y-6 text-xs">
        {/* Class Routine Single-Source-of-Truth Callout */}
        <div className="rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Calendar size={18} className="text-blue-600" />
            <div>
              <div className="font-bold text-sm">Class Routine Sync (Single Source of Truth)</div>
              <p className="text-gray-500">
                Public class routines sync directly from Education OS Curriculum & Timetable.
              </p>
            </div>
          </div>
          <Link
            href="/dashboard/academic"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold"
          >
            <span>Manage Class Routine</span>
            <ExternalLink size={13} />
          </Link>
        </div>

        {/* 1. Fee Structure Manager */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void apiCreate(
                "/api/v1/website/admin/fees",
                {
                  ...feeForm,
                  admission_fee: Number(feeForm.admission_fee || 0),
                  tuition_fee_monthly: Number(feeForm.tuition_fee_monthly || 0),
                  session_fee: feeForm.session_fee ? Number(feeForm.session_fee) : null,
                  exam_fee: feeForm.exam_fee ? Number(feeForm.exam_fee) : null,
                },
                () =>
                  setFeeForm({
                    academic_year: "2026-27",
                    class_name: "",
                    class_name_bn: "",
                    admission_fee: "0",
                    tuition_fee_monthly: "0",
                    session_fee: "",
                    exam_fee: "",
                    waiver_summary: "",
                    notes: "",
                  }),
                "Fee entry"
              );
            }}
            className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3"
          >
            <h3 className="font-bold text-sm flex items-center gap-2">
              <CreditCard size={15} className="text-emerald-600" />
              <span>Add Class Fee Structure</span>
            </h3>
            <div className="grid grid-cols-3 gap-2">
              <input
                required
                placeholder="Class (e.g. Play Group)"
                value={feeForm.class_name}
                onChange={(e) => setFeeForm({ ...feeForm, class_name: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Class (BN)"
                value={feeForm.class_name_bn}
                onChange={(e) => setFeeForm({ ...feeForm, class_name_bn: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Session (e.g. 2026-27)"
                value={feeForm.academic_year}
                onChange={(e) => setFeeForm({ ...feeForm, academic_year: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
            </div>
            <div className="grid grid-cols-4 gap-2">
              <input
                type="number"
                min="0"
                required
                placeholder="Admission Fee"
                value={feeForm.admission_fee}
                onChange={(e) => setFeeForm({ ...feeForm, admission_fee: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                type="number"
                min="0"
                required
                placeholder="Monthly Tuition"
                value={feeForm.tuition_fee_monthly}
                onChange={(e) => setFeeForm({ ...feeForm, tuition_fee_monthly: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                type="number"
                min="0"
                placeholder="Session Fee"
                value={feeForm.session_fee}
                onChange={(e) => setFeeForm({ ...feeForm, session_fee: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                type="number"
                min="0"
                placeholder="Exam Fee"
                value={feeForm.exam_fee}
                onChange={(e) => setFeeForm({ ...feeForm, exam_fee: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
            </div>
            <input
              placeholder="Waiver / Note (e.g. 25% admission waiver available)"
              value={feeForm.waiver_summary}
              onChange={(e) => setFeeForm({ ...feeForm, waiver_summary: e.target.value })}
              className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
            <button
              type="submit"
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold inline-flex items-center justify-center gap-1.5"
            >
              <Plus size={14} />
              <span>Save Fee Row</span>
            </button>
          </form>

          <div className="lg:col-span-7 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3">
            <h3 className="font-bold text-sm">Published Fee Structure ({fees.length})</h3>
            {fees.length === 0 ? (
              <p className="text-gray-500 py-4">No class fee rows configured yet. Add approved fee entries to publish them on /fee-structure.</p>
            ) : (
              <div className="divide-y divide-gray-100 dark:divide-white/5">
                {fees.map((f) => (
                  <div key={f.id} className="py-2.5 flex items-center justify-between gap-3">
                    <div>
                      <span className="font-bold">{f.class_name}</span>{" "}
                      <span className="text-gray-400 font-mono">({f.academic_year})</span>
                      <div className="text-gray-500">
                        Admission: ৳{f.admission_fee} • Tuition: ৳{f.tuition_fee_monthly}/mo
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          void apiPatch(
                            `/api/v1/website/admin/fees/${f.id}`,
                            { is_public: !f.is_public },
                            "Fee visibility"
                          )
                        }
                        className="px-2 py-1 rounded-lg border border-gray-200 dark:border-white/15 text-[10px] font-semibold"
                      >
                        {f.is_public ? "Public" : "Hidden"}
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void apiDelete(`/api/v1/website/admin/fees/${f.id}`, "Fee entry")}
                        className="p-1.5 rounded-lg text-red-600 hover:bg-red-50"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* 2. Examination Schedule Manager */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void apiCreate(
                "/api/v1/website/admin/exams",
                {
                  ...examForm,
                  exam_date: examForm.exam_date || null,
                },
                () =>
                  setExamForm({
                    exam_name: "",
                    exam_name_bn: "",
                    term: "First Term",
                    academic_year: "2026-27",
                    class_name: "",
                    subject_name: "",
                    subject_name_bn: "",
                    exam_date: "",
                    start_time: "09:30 AM",
                    end_time: "12:00 PM",
                    room_number: "",
                    syllabus_note: "",
                  }),
                "Exam schedule"
              );
            }}
            className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3"
          >
            <h3 className="font-bold text-sm">Add Examination Schedule</h3>
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                placeholder="Exam Name (e.g. Mid-Term 2026)"
                value={examForm.exam_name}
                onChange={(e) => setExamForm({ ...examForm, exam_name: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Exam Name (BN)"
                value={examForm.exam_name_bn}
                onChange={(e) => setExamForm({ ...examForm, exam_name_bn: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Term (e.g. First Term)"
                value={examForm.term}
                onChange={(e) => setExamForm({ ...examForm, term: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                required
                placeholder="Class (e.g. Class 3)"
                value={examForm.class_name}
                onChange={(e) => setExamForm({ ...examForm, class_name: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                required
                placeholder="Subject (e.g. Mathematics)"
                value={examForm.subject_name}
                onChange={(e) => setExamForm({ ...examForm, subject_name: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Subject (BN)"
                value={examForm.subject_name_bn}
                onChange={(e) => setExamForm({ ...examForm, subject_name_bn: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                type="date"
                value={examForm.exam_date}
                onChange={(e) => setExamForm({ ...examForm, exam_date: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Room (e.g. Room 201)"
                value={examForm.room_number}
                onChange={(e) => setExamForm({ ...examForm, room_number: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Start Time (e.g. 09:30 AM)"
                value={examForm.start_time}
                onChange={(e) => setExamForm({ ...examForm, start_time: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="End Time (e.g. 12:00 PM)"
                value={examForm.end_time}
                onChange={(e) => setExamForm({ ...examForm, end_time: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
            </div>
            <button
              type="submit"
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold inline-flex items-center justify-center gap-1.5"
            >
              <Plus size={14} />
              <span>Add Exam Slot</span>
            </button>
          </form>

          <div className="lg:col-span-7 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3">
            <h3 className="font-bold text-sm">Examination Schedule ({examSchedules.length})</h3>
            {examSchedules.length === 0 ? (
              <p className="text-gray-500 py-4">No exam timetable entries published yet.</p>
            ) : (
              <div className="divide-y divide-gray-100 dark:divide-white/5">
                {examSchedules.map((ex) => (
                  <div key={ex.id} className="py-2.5 flex items-center justify-between gap-3">
                    <div>
                      <span className="font-bold">{ex.exam_name}</span> • {ex.class_name} — {ex.subject_name}
                      <div className="text-gray-500 font-mono">
                        {ex.exam_date || "Date TBA"} • {ex.start_time || ""} {ex.room_number ? `• ${ex.room_number}` : ""}
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void apiDelete(`/api/v1/website/admin/exams/${ex.id}`, "Exam schedule")}
                      className="p-1.5 rounded-lg text-red-600 hover:bg-red-50"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* 3. Marks Distribution Manager */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void apiCreate(
                "/api/v1/website/admin/marks-distribution",
                {
                  ...marksForm,
                  written_marks: Number(marksForm.written_marks || 0),
                  mcq_or_oral_marks: Number(marksForm.mcq_or_oral_marks || 0),
                  practical_or_ca_marks: Number(marksForm.practical_or_ca_marks || 0),
                  total_marks: Number(marksForm.total_marks || 100),
                  pass_marks: Number(marksForm.pass_marks || 33),
                },
                () =>
                  setMarksForm({
                    class_name: "",
                    subject_name: "",
                    subject_name_bn: "",
                    written_marks: "70",
                    mcq_or_oral_marks: "20",
                    practical_or_ca_marks: "10",
                    total_marks: "100",
                    pass_marks: "33",
                    grading_notes: "",
                  }),
                "Marks distribution"
              );
            }}
            className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3"
          >
            <h3 className="font-bold text-sm flex items-center gap-2">
              <FileSpreadsheet size={15} className="text-indigo-600" />
              <span>Add Marks Distribution</span>
            </h3>
            <div className="grid grid-cols-3 gap-2">
              <input
                required
                placeholder="Class (e.g. Class 5)"
                value={marksForm.class_name}
                onChange={(e) => setMarksForm({ ...marksForm, class_name: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                required
                placeholder="Subject (e.g. English)"
                value={marksForm.subject_name}
                onChange={(e) => setMarksForm({ ...marksForm, subject_name: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
              <input
                placeholder="Subject (BN)"
                value={marksForm.subject_name_bn}
                onChange={(e) => setMarksForm({ ...marksForm, subject_name_bn: e.target.value })}
                className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
              />
            </div>
            <div className="grid grid-cols-5 gap-1.5">
              <input type="number" placeholder="Written" value={marksForm.written_marks} onChange={(e) => setMarksForm({ ...marksForm, written_marks: e.target.value })} className="rounded-lg border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-2 py-1.5" />
              <input type="number" placeholder="MCQ" value={marksForm.mcq_or_oral_marks} onChange={(e) => setMarksForm({ ...marksForm, mcq_or_oral_marks: e.target.value })} className="rounded-lg border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-2 py-1.5" />
              <input type="number" placeholder="CA" value={marksForm.practical_or_ca_marks} onChange={(e) => setMarksForm({ ...marksForm, practical_or_ca_marks: e.target.value })} className="rounded-lg border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-2 py-1.5" />
              <input type="number" placeholder="Total" value={marksForm.total_marks} onChange={(e) => setMarksForm({ ...marksForm, total_marks: e.target.value })} className="rounded-lg border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-2 py-1.5" />
              <input type="number" placeholder="Pass" value={marksForm.pass_marks} onChange={(e) => setMarksForm({ ...marksForm, pass_marks: e.target.value })} className="rounded-lg border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-2 py-1.5" />
            </div>
            <button
              type="submit"
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold inline-flex items-center justify-center gap-1.5"
            >
              <Plus size={14} />
              <span>Save Marks Blueprint</span>
            </button>
          </form>

          <div className="lg:col-span-7 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3">
            <h3 className="font-bold text-sm">Marks Distribution ({marksDistributions.length})</h3>
            {marksDistributions.length === 0 ? (
              <p className="text-gray-500 py-4">No marks distribution rows yet.</p>
            ) : (
              <div className="divide-y divide-gray-100 dark:divide-white/5">
                {marksDistributions.map((m) => (
                  <div key={m.id} className="py-2.5 flex items-center justify-between gap-3">
                    <div>
                      <span className="font-bold">{m.class_name}</span> — {m.subject_name}
                      <div className="text-gray-500 font-mono">
                        W:{m.written_marks} + O/M:{m.mcq_or_oral_marks} + CA:{m.practical_or_ca_marks} = {m.total_marks} (Pass {m.pass_marks})
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void apiDelete(`/api/v1/website/admin/marks-distribution/${m.id}`, "Marks entry")}
                      className="p-1.5 rounded-lg text-red-600 hover:bg-red-50"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // Events & Leadership Mode
  return (
    <div className="space-y-6 text-xs">
      {/* 1. Events Manager */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void apiCreate(
              "/api/v1/website/admin/events",
              {
                ...eventForm,
                event_date: eventForm.event_date || null,
                end_date: eventForm.end_date || null,
                cover_image_url: eventForm.cover_image_url.trim() || null,
              },
              () =>
                setEventForm({
                  title: "",
                  title_bn: "",
                  category: "ACADEMIC",
                  event_date: "",
                  end_date: "",
                  time_label: "",
                  venue: "",
                  venue_bn: "",
                  description: "",
                  description_bn: "",
                  cover_image_url: "",
                  is_featured: false,
                }),
              "School event"
            );
          }}
          className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3"
        >
          <h3 className="font-bold text-sm flex items-center gap-2">
            <Calendar size={15} className="text-emerald-600" />
            <span>Create School Event</span>
          </h3>
          <input
            required
            placeholder="Event Title (English)"
            value={eventForm.title}
            onChange={(e) => setEventForm({ ...eventForm, title: e.target.value })}
            className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
          />
          <input
            placeholder="Event Title (Bengali)"
            value={eventForm.title_bn}
            onChange={(e) => setEventForm({ ...eventForm, title_bn: e.target.value })}
            className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
          />
          <div className="grid grid-cols-2 gap-2">
            <select
              value={eventForm.category}
              onChange={(e) => setEventForm({ ...eventForm, category: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            >
              {["ACADEMIC", "ADMISSION", "CULTURAL", "SPORTS", "CELEBRATION", "HOLIDAY"].map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
            <input
              type="date"
              value={eventForm.event_date}
              onChange={(e) => setEventForm({ ...eventForm, event_date: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <input
              placeholder="Time (e.g. 9:00 AM - 12:00 PM)"
              value={eventForm.time_label}
              onChange={(e) => setEventForm({ ...eventForm, time_label: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
            <input
              placeholder="Venue (EN)"
              value={eventForm.venue}
              onChange={(e) => setEventForm({ ...eventForm, venue: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <input
            placeholder="Venue (BN)"
            value={eventForm.venue_bn}
            onChange={(e) => setEventForm({ ...eventForm, venue_bn: e.target.value })}
            className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
          />
          <textarea
            rows={2}
            placeholder="Description (EN)..."
            value={eventForm.description}
            onChange={(e) => setEventForm({ ...eventForm, description: e.target.value })}
            className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
          />
          <textarea
            rows={2}
            placeholder="Description (BN)..."
            value={eventForm.description_bn}
            onChange={(e) => setEventForm({ ...eventForm, description_bn: e.target.value })}
            className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
          />
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={eventForm.is_featured}
              onChange={(e) => setEventForm({ ...eventForm, is_featured: e.target.checked })}
            />
            <span>Feature on Homepage</span>
          </label>
          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold"
          >
            Publish Event
          </button>
        </form>

        <div className="lg:col-span-7 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3">
          <h3 className="font-bold text-sm">School Events ({events.length})</h3>
          {events.length === 0 ? (
            <p className="text-gray-500 py-4">No events published yet.</p>
          ) : (
            <div className="divide-y divide-gray-100 dark:divide-white/5">
              {events.map((ev) => (
                <div key={ev.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div>
                    <span className="font-bold">{ev.title}</span>{" "}
                    <span className="px-2 py-0.5 rounded bg-gray-100 dark:bg-white/10 text-[10px]">{ev.category}</span>
                    <div className="text-gray-500">
                      {ev.event_date || "Ongoing"} {ev.venue ? `• ${ev.venue}` : ""}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void apiDelete(`/api/v1/website/admin/events/${ev.id}`, "School event")}
                    className="p-1.5 rounded-lg text-red-600 hover:bg-red-50"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 2. Leadership Directory Manager */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void apiCreate(
              "/api/v1/website/admin/leadership",
              leaderForm,
              () =>
                setLeaderForm({
                  full_name: "",
                  full_name_bn: "",
                  role_title: "",
                  role_title_bn: "",
                  category: "ADMINISTRATION",
                  qualification: "",
                  photo_url: "",
                  message: "",
                  message_bn: "",
                  email_public: "",
                  is_featured_principal: false,
                }),
              "Leadership member"
            );
          }}
          className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3"
        >
          <h3 className="font-bold text-sm flex items-center gap-2">
            <Users size={15} className="text-blue-600" />
            <span>Add Principal / Administration Member</span>
          </h3>
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              placeholder="Full Name (EN)"
              value={leaderForm.full_name}
              onChange={(e) => setLeaderForm({ ...leaderForm, full_name: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
            <input
              placeholder="Full Name (BN)"
              value={leaderForm.full_name_bn}
              onChange={(e) => setLeaderForm({ ...leaderForm, full_name_bn: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
            <input
              required
              placeholder="Role Title (e.g. Principal)"
              value={leaderForm.role_title}
              onChange={(e) => setLeaderForm({ ...leaderForm, role_title: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
            <input
              placeholder="Role Title (BN)"
              value={leaderForm.role_title_bn}
              onChange={(e) => setLeaderForm({ ...leaderForm, role_title_bn: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <select
              value={leaderForm.category}
              onChange={(e) => setLeaderForm({ ...leaderForm, category: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            >
              {["PRINCIPAL", "VICE_PRINCIPAL", "GOVERNING_BODY", "ADMINISTRATION"].map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
            <input
              placeholder="Qualification (optional)"
              value={leaderForm.qualification}
              onChange={(e) => setLeaderForm({ ...leaderForm, qualification: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <input
              placeholder="Photo URL (from Media Library)"
              value={leaderForm.photo_url}
              onChange={(e) => setLeaderForm({ ...leaderForm, photo_url: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
            <input
              type="email"
              placeholder="Public Email (optional)"
              value={leaderForm.email_public}
              onChange={(e) => setLeaderForm({ ...leaderForm, email_public: e.target.value })}
              className="rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
            />
          </div>
          <textarea
            rows={2}
            placeholder="Welcome Message / Bio (EN)"
            value={leaderForm.message}
            onChange={(e) => setLeaderForm({ ...leaderForm, message: e.target.value })}
            className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
          />
          <textarea
            rows={2}
            placeholder="Welcome Message / Bio (BN)"
            value={leaderForm.message_bn}
            onChange={(e) => setLeaderForm({ ...leaderForm, message_bn: e.target.value })}
            className="w-full rounded-xl border border-gray-200 dark:border-white/10 bg-gray-50 dark:bg-black/30 px-3 py-2"
          />
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={leaderForm.is_featured_principal}
              onChange={(e) => setLeaderForm({ ...leaderForm, is_featured_principal: e.target.checked })}
            />
            <span>Feature as Principal on Homepage & /principal-message</span>
          </label>
          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold"
          >
            Save Leadership Profile
          </button>
        </form>

        <div className="lg:col-span-7 rounded-2xl bg-white dark:bg-[#0f0f11] border border-gray-200 dark:border-white/10 p-6 space-y-3">
          <h3 className="font-bold text-sm">Leadership & Administration Directory ({leadership.length})</h3>
          {leadership.length === 0 ? (
            <p className="text-gray-500 py-4">No leadership profiles published yet.</p>
          ) : (
            <div className="divide-y divide-gray-100 dark:divide-white/5">
              {leadership.map((m) => (
                <div key={m.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div>
                    <span className="font-bold">{m.full_name}</span> — {m.role_title}
                    {m.is_featured_principal && (
                      <span className="ml-2 px-2 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-bold">
                        FEATURED PRINCIPAL
                      </span>
                    )}
                    <div className="text-gray-500">{m.category}</div>
                  </div>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void apiDelete(`/api/v1/website/admin/leadership/${m.id}`, "Leadership member")}
                    className="p-1.5 rounded-lg text-red-600 hover:bg-red-50"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}


"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiRequest } from "../../services/api";

interface CandidateProfile {
    resume: string | null;
    resume_filename: string | null;
}

interface JobRecommendation {
    job_id: number;
    job_title: string;
    match_percentage: number;
    skill_score: number;
    experience_score: number;
    competency_score: number;
    suggestions?: string[];
}

interface RecommendationResponse {
    message: string;
    total_recommendations: number;
    recommendations: JobRecommendation[];
}

function ScoreCircle({
    label,
    score,
    size = 110,
}: {
    label: string;
    score: number;
    size?: number;
}) {
    const percentage = Math.max(0, Math.min(100, score || 0));

    return (
        <div className="flex flex-col items-center gap-3">
            <div
                className="relative flex items-center justify-center rounded-full"
                style={{
                    width: size,
                    height: size,
                    background: `conic-gradient(#3b82f6 ${percentage}%, #1e293b ${percentage}%)`,
                }}
            >
                <div
                    className="absolute flex items-center justify-center rounded-full bg-slate-900"
                    style={{
                        width: size - 12,
                        height: size - 12,
                    }}
                >
                    <span className="text-xl font-bold text-white">
                        {percentage.toFixed(percentage % 1 ? 1 : 0)}%
                    </span>
                </div>
            </div>

            <span className="text-sm text-slate-400 text-center">
                {label}
            </span>
        </div>
    );
}

export default function JobMatcherPage() {
    const router = useRouter();

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [recommendations, setRecommendations] = useState<
        JobRecommendation[]
    >([]);

    useEffect(() => {
        let cancelled = false;

        async function loadRecommendations() {
            try {
                const token = localStorage.getItem("access_token");

                if (!token) {
                    router.replace("/login");
                    return;
                }

                // Check candidate profile and resume
                const profile = await apiRequest(
                    "/candidate/profile"
                ) as CandidateProfile;

                if (cancelled) return;

                if (!profile.resume) {
                    router.replace("/profile");
                    return;
                }

                // Fetch AI job recommendations
                const response = await apiRequest(
                    "/resume-job-matching/recommendations"
                ) as RecommendationResponse;

                if (cancelled) return;

                setRecommendations(response.recommendations ?? []);

            } catch (err) {
                if (cancelled) return;

                const status =
                    err && typeof err === "object" && "status" in err
                        ? (err as { status?: number }).status
                        : undefined;

                if (status === 401) {
                    localStorage.removeItem("access_token");
                    router.replace("/login");
                    return;
                }

                if (status === 404) {
                    router.replace("/profile");
                    return;
                }

                setError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load job recommendations."
                );
            } finally {
                if (!cancelled) {
                    setLoading(false);
                }
            }
        }

        loadRecommendations();

        return () => {
            cancelled = true;
        };
    }, [router]);

    // Loading State
    if (loading) {
        return (
            <main className="min-h-screen bg-slate-950 text-white flex items-center justify-center">
                <div className="text-center">
                    <div className="mx-auto mb-5 h-10 w-10 animate-spin rounded-full border-4 border-slate-700 border-t-blue-500" />

                    <p className="text-slate-300">
                        Analysing your resume and finding matching jobs...
                    </p>
                </div>
            </main>
        );
    }

    // Error State
    if (error) {
        return (
            <main className="min-h-screen bg-slate-950 text-white flex items-center justify-center px-6">
                <div className="max-w-md text-center">
                    <p className="text-red-400 mb-5">
                        {error}
                    </p>

                    <button
                        onClick={() => router.push("/dashboard")}
                        className="rounded-lg bg-blue-600 px-5 py-3 hover:bg-blue-500"
                    >
                        Back to Dashboard
                    </button>
                </div>
            </main>
        );
    }

    return (
        <main className="min-h-screen bg-slate-950 text-white">

            {/* NAVIGATION */}
            <nav className="border-b border-slate-800">
                <div className="mx-auto max-w-7xl px-6 py-5 flex items-center justify-between">

                    <h1 className="text-2xl font-bold">
                        <span className="text-blue-500">Hire</span>Swipe
                    </h1>

                    <button
                        onClick={() => router.push("/dashboard")}
                        className="rounded-lg border border-slate-700 px-4 py-2 text-sm hover:border-blue-500"
                    >
                        Back to Dashboard
                    </button>

                </div>
            </nav>

            <div className="mx-auto max-w-7xl px-6 py-10">

                {/* PAGE HEADER */}
                <section className="mb-10">
                    <p className="mb-2 text-sm uppercase tracking-wider text-blue-400">
                        Intelligent Job Recommendations
                    </p>

                    <h2 className="text-3xl font-bold md:text-4xl">
                        AI Job Matcher
                    </h2>

                    <p className="mt-3 text-slate-400">
                        Discover opportunities matched to your skills,
                        experience and competencies.
                    </p>
                </section>

                {/* RECOMMENDATION COUNT */}
                <div className="mb-8 flex items-center justify-between">

                    <h3 className="text-xl font-semibold">
                        Recommended Jobs
                    </h3>

                    <span className="rounded-full bg-blue-500/10 px-4 py-2 text-sm text-blue-400">
                        {recommendations.length} jobs found
                    </span>

                </div>

                {/* EMPTY STATE */}
                {recommendations.length === 0 ? (

                    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-10 text-center">

                        <div className="mb-4 text-5xl">
                            🔍
                        </div>

                        <h3 className="text-xl font-semibold">
                            No matching jobs found
                        </h3>

                        <p className="mt-2 text-slate-400">
                            We couldn't find matching jobs for your resume
                            right now.
                        </p>

                        <button
                            onClick={() => router.push("/jobs")}
                            className="mt-6 rounded-lg bg-blue-600 px-5 py-3 hover:bg-blue-500"
                        >
                            Browse All Jobs
                        </button>

                    </div>

                ) : (

                    <div className="space-y-7">

                        {recommendations.map((job) => (

                            <article
                                key={job.job_id}
                                className="rounded-2xl border border-slate-800 bg-slate-900 p-6 md:p-8"
                            >

                                {/* JOB HEADER */}
                                <div className="mb-8 flex flex-wrap items-center justify-between gap-4">

                                    <div>
                                        <p className="mb-2 text-sm text-blue-400">
                                            Recommended for you
                                        </p>

                                        <h3 className="text-2xl font-bold">
                                            {job.job_title}
                                        </h3>
                                    </div>

                                    <button
                                        onClick={() =>
                                            router.push(`/jobs/${job.job_id}`)
                                        }
                                        className="rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold hover:bg-blue-500"
                                    >
                                        View Job
                                    </button>

                                </div>

                                {/* FOUR PROGRESSING CIRCLES */}
                                <section className="mb-8 rounded-xl bg-slate-950/70 p-6">

                                    <div className="grid grid-cols-2 items-center gap-8 md:grid-cols-4">

                                        {/* OVERALL MATCH */}
                                        <div className="col-span-2 flex justify-center md:col-span-1">
                                            <ScoreCircle
                                                label="Overall Match"
                                                score={job.match_percentage}
                                                size={145}
                                            />
                                        </div>

                                        {/* SKILL SCORE */}
                                        <ScoreCircle
                                            label="Skill Score"
                                            score={job.skill_score}
                                        />

                                        {/* EMPLOYMENT SCORE */}
                                        <ScoreCircle
                                            label="Employment Score"
                                            score={job.experience_score}
                                        />

                                        {/* COMPETENCY SCORE */}
                                        <ScoreCircle
                                            label="Competency Score"
                                            score={job.competency_score}
                                        />

                                    </div>

                                </section>

                                {/* AI SUGGESTIONS */}
                                <section className="rounded-xl border border-blue-500/20 bg-blue-500/5 p-6">

                                    <div className="mb-5 flex items-center gap-3">

                                        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/15 text-xl">
                                            ✨
                                        </div>

                                        <div>
                                            <h4 className="font-semibold text-white">
                                                AI Suggestions
                                            </h4>

                                            <p className="text-xs text-slate-400">
                                                Recommendations to improve your profile
                                            </p>
                                        </div>

                                    </div>

                                    <div className="space-y-4">

                                        {job.suggestions && job.suggestions.length > 0 ? (

                                            job.suggestions.map((suggestion, index) => (

                                                <div
                                                    key={index}
                                                    className="flex gap-3 rounded-lg bg-slate-900/80 p-4"
                                                >
                                                    <span className="mt-0.5 text-blue-400">
                                                        {index + 1}.
                                                    </span>

                                                    <p className="text-sm leading-7 text-slate-300">
                                                        {suggestion}
                                                    </p>

                                                </div>

                                            ))

                                        ) : (

                                            <p className="text-sm text-slate-400">
                                                No suggestions available.
                                            </p>

                                        )}

                                    </div>

                                </section>

                            </article>

                        ))}

                    </div>

                )}

            </div>

        </main>
    );
}

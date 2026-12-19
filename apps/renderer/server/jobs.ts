import fs from "node:fs";
import path from "node:path";

export type JobStatus = "queued" | "running" | "done" | "error";

export type JobOutputs = {
  reel: string;
  thumb: string;
  timeline: string;
  audioDir: string;
};

export type JobRecord = {
  jobId: string;
  status: JobStatus;
  progress: number;
  error: string | null;
  phase: string | null;
  outputs: JobOutputs | null;
  urls: { reel: string; thumb: string; timeline: string } | null;
};

const jobs = new Map<string, JobRecord>();

export function jobDir(dataDir: string, jobId: string): string {
  return path.join(dataDir, "jobs", jobId);
}

export function assertJobId(jobId: string): void {
  if (!/^[A-Za-z0-9_-]{1,80}$/.test(jobId)) {
    throw Object.assign(new Error("jobId must match [A-Za-z0-9_-]{1,80}"), { statusCode: 400 });
  }
}

export function getJob(jobId: string): JobRecord | undefined {
  return jobs.get(jobId);
}

export function loadJobFromDisk(dataDir: string, jobId: string): JobRecord | undefined {
  const statusPath = path.join(jobDir(dataDir, jobId), "status.json");
  if (!fs.existsSync(statusPath)) return undefined;
  try {
    return JSON.parse(fs.readFileSync(statusPath, "utf8")) as JobRecord;
  } catch {
    return undefined;
  }
}

export function putJob(dataDir: string, job: JobRecord): JobRecord {
  jobs.set(job.jobId, job);
  const dir = jobDir(dataDir, job.jobId);
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, "status.json"), JSON.stringify(job, null, 2));
  return job;
}

export function patchJob(dataDir: string, jobId: string, patch: Partial<JobRecord>): JobRecord {
  const current = jobs.get(jobId);
  if (!current) throw new Error(`unknown job ${jobId}`);
  const next = { ...current, ...patch, jobId };
  return putJob(dataDir, next);
}

export function outputsFor(dataDir: string, jobId: string): { outputs: JobOutputs; urls: JobRecord["urls"] } {
  const dir = jobDir(dataDir, jobId);
  return {
    outputs: {
      reel: path.join(dir, "reel.mp4"),
      thumb: path.join(dir, "thumb.png"),
      timeline: path.join(dir, "timeline.json"),
      audioDir: path.join(dir, "audio"),
    },
    urls: {
      reel: `/files/jobs/${jobId}/reel.mp4`,
      thumb: `/files/jobs/${jobId}/thumb.png`,
      timeline: `/files/jobs/${jobId}/timeline.json`,
    },
  };
}

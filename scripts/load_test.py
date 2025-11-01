#!/usr/bin/env python3
"""
Load testing script for the Task Queue System.

This script submits multiple jobs to test the system's performance
and capacity under load.
"""

import requests
import time
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict

API_BASE_URL = "http://localhost:8000"


def submit_job(job_type: str, job_data: dict, job_number: int) -> Dict:
    """
    Submit a single job to the API.

    Args:
        job_type: Type of job (email or image_resize)
        job_data: Job input data
        job_number: Job number for tracking

    Returns:
        Dictionary with job submission result
    """
    try:
        response = requests.post(
            f"{API_BASE_URL}/jobs",
            json={"type": job_type, "data": job_data},
            timeout=10
        )
        response.raise_for_status()
        job = response.json()
        return {
            "success": True,
            "job_id": job["id"],
            "job_number": job_number,
            "status_code": response.status_code
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "job_number": job_number,
            "error": str(e)
        }


def check_job_status(job_id: str) -> Dict:
    """Check the status of a job"""
    try:
        response = requests.get(f"{API_BASE_URL}/jobs/{job_id}", timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}


def run_load_test(
    num_jobs: int,
    job_type: str,
    concurrent: int = 10,
    verbose: bool = False
) -> None:
    """
    Run load test by submitting multiple jobs.

    Args:
        num_jobs: Total number of jobs to submit
        job_type: Type of jobs to submit (email or image_resize)
        concurrent: Number of concurrent requests
        verbose: Print detailed output
    """
    print(f"\n{'='*60}")
    print(f"Task Queue System - Load Test")
    print(f"{'='*60}")
    print(f"Jobs to submit: {num_jobs}")
    print(f"Job type: {job_type}")
    print(f"Concurrent requests: {concurrent}")
    print(f"{'='*60}\n")

    # Generate job data based on type
    jobs_data = []
    for i in range(num_jobs):
        if job_type == "email":
            data = {
                "to": f"user{i}@example.com",
                "subject": f"Test Email #{i}"
            }
        else:  # image_resize
            data = {
                "image_url": f"https://upload.wikimedia.org/wikipedia/commons/9/99/Black_square{i}.jpg",
                "width": 800,
                "height": 600
            }
        jobs_data.append((job_type, data, i + 1))

    # Submit jobs concurrently
    start_time = time.time()
    successful_jobs = []
    failed_jobs = []

    print("Submitting jobs...")
    with ThreadPoolExecutor(max_workers=concurrent) as executor:
        futures = [
            executor.submit(submit_job, jtype, jdata, jnum)
            for jtype, jdata, jnum in jobs_data
        ]

        for future in as_completed(futures):
            result = future.result()
            if result["success"]:
                successful_jobs.append(result)
                if verbose:
                    print(f"[OK] Job {result['job_number']}: {result['job_id']}")
            else:
                failed_jobs.append(result)
                if verbose:
                    print(f"[FAIL] Job {result['job_number']}: {result['error']}")

    submission_time = time.time() - start_time

    # Print results
    print(f"\n{'='*60}")
    print("Submission Results:")
    print(f"{'='*60}")
    print(f"Total jobs: {num_jobs}")
    print(f"Successful: {len(successful_jobs)}")
    print(f"Failed: {len(failed_jobs)}")
    print(f"Time taken: {submission_time:.2f} seconds")
    print(f"Submission rate: {num_jobs / submission_time:.2f} jobs/sec")
    print(f"{'='*60}\n")

    if failed_jobs:
        print("Failed jobs:")
        for job in failed_jobs[:10]:  # Show first 10 failures
            print(f"  Job {job['job_number']}: {job['error']}")
        if len(failed_jobs) > 10:
            print(f"  ... and {len(failed_jobs) - 10} more")
        print()

    # Check status of a sample of jobs
    if successful_jobs and len(successful_jobs) > 0:
        print("Checking status of sample jobs...")
        sample_size = min(5, len(successful_jobs))
        sample_jobs = successful_jobs[:sample_size]

        for job in sample_jobs:
            status = check_job_status(job["job_id"])
            if "error" not in status:
                print(f"  Job {job['job_id']}: {status['status']}")
            else:
                print(f"  Job {job['job_id']}: Error checking status")
        print()

    print("Load test completed!")
    print(f"\nView all jobs at: {API_BASE_URL}/jobs")
    print(f"RabbitMQ Management UI: http://localhost:15672")
    print(f"API Documentation: {API_BASE_URL}/docs\n")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Load testing script for Task Queue System"
    )
    parser.add_argument(
        "-n", "--num-jobs",
        type=int,
        default=100,
        help="Number of jobs to submit (default: 100)"
    )
    parser.add_argument(
        "-t", "--type",
        choices=["email", "image_resize"],
        default="email",
        help="Type of jobs to submit (default: email)"
    )
    parser.add_argument(
        "-c", "--concurrent",
        type=int,
        default=10,
        help="Number of concurrent requests (default: 10)"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Print detailed output"
    )

    args = parser.parse_args()

    # Check if API is available
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"Error: Cannot connect to API at {API_BASE_URL}")
        print(f"Make sure the API is running with: docker-compose up")
        print(f"Error details: {e}")
        sys.exit(1)

    # Run the load test
    try:
        run_load_test(
            num_jobs=args.num_jobs,
            job_type=args.type,
            concurrent=args.concurrent,
            verbose=args.verbose
        )
    except KeyboardInterrupt:
        print("\n\nLoad test interrupted by user")
        sys.exit(0)


if __name__ == "__main__":
    main()

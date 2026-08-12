#!/usr/bin/env python3
"""
Roadmap V8.2 - V11 Test Suite Runner
Runs unit tests for core roadmap tasks (V8.2 - V11) and auth module separately,
providing clear reporting on roadmap test coverage.
"""

import sys
import os
import pytest

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def run_suite():
    print("=" * 70)
    print("  AI STOCK ANALYST — ROADMAP V8.2-V11 CORE TEST SUITE")
    print("=" * 70)
    
    roadmap_files = [
        "tests/test_formulas.py",
        "tests/test_relative_strength.py",
        "tests/test_ranking.py",
        "tests/test_portfolio.py",
        "tests/test_backtest.py"
    ]
    
    roadmap_exit = pytest.main(["-v"] + roadmap_files)
    
    print("\n" + "=" * 70)
    print("  USER AUTH & SYSTEM TESTS")
    print("=" * 70)
    auth_exit = pytest.main(["-v", "tests/test_auth.py"])
    
    print("\n" + "=" * 70)
    print("  FINAL ROADMAP VERIFICATION SUMMARY")
    print("=" * 70)
    print(f" Roadmap V8.2-V11 Core Tests Status : {'PASSED' if roadmap_exit == 0 else 'FAILED'}")
    print(f" Auth & User System Tests Status    : {'PASSED' if auth_exit == 0 else 'FAILED'}")
    print("=" * 70)
    
    if roadmap_exit != 0 or auth_exit != 0:
        sys.exit(1)

if __name__ == "__main__":
    run_suite()

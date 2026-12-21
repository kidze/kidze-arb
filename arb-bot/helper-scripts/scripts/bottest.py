"""Plumbing test: the same bot with orders only 0.1% away, so that it gets many fills within minutes. Own data folder; the results mean nothing."""
import sys, asyncio
sys.path.insert(0, sys.argv[1]); import engine as E
E.X, E.M, E.MIN_SAMPLES, E.SIZE, E.BRAKE_HOUR, E.BRAKE_DAY = 0.001, 0.0002, 30, 200.0, 1e9, 1e9
import bot
b = bot.Bot(); asyncio.run(b.run(float(sys.argv[2]) / 60)); bot.report()

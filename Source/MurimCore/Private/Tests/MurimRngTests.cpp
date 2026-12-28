#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Math/UnrealMathUtility.h"
#include "Misc/AutomationTest.h"
#include "MurimRng.h"
#include <limits>

namespace MurimRngTests
{
constexpr EAutomationTestFlags GRngTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr uint64 GSplitMixIncrement = 0x9E3779B97F4A7C15ULL;
} // namespace MurimRngTests

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRngSplitMixGoldenTest, "MurimCore.Rng.SplitMix64GoldenVectorsAndState",
                                 MurimRngTests::GRngTestFlags)

bool FMurimRngSplitMixGoldenTest::RunTest(const FString& Parameters)
{
	// 1. Default constructor seed (20260101ULL), GetState progression, and golden SplitMix64 reference vectors.
	FMurimRng DefaultRng;
	TestEqual(TEXT("Default seed state == 20260101ULL"), DefaultRng.GetState(), uint64(20260101ULL));
	TestEqual(TEXT("Default seed draw 1"), DefaultRng.NextUInt64(), uint64(0xF2ACD20EC0FAD03AULL));
	TestEqual(TEXT("Default seed state 1"), DefaultRng.GetState(), uint64(0x9E3779B9807FA11AULL));
	TestEqual(TEXT("Default seed draw 2"), DefaultRng.NextUInt64(), uint64(0x2C482C33D2AB04C6ULL));
	TestEqual(TEXT("Default seed state 2"), DefaultRng.GetState(), uint64(0x3C6EF372FFCA1D2FULL));
	TestEqual(TEXT("Default seed draw 3"), DefaultRng.NextUInt64(), uint64(0xC0FA83C1251E50B4ULL));
	TestEqual(TEXT("Default seed state 3"), DefaultRng.GetState(), uint64(0xDAA66D2C7F149944ULL));

	// 2. Seed 0ULL golden SplitMix64 vectors (kills every shift/multiplier/increment constant mutation).
	FMurimRng ZeroRng(0ULL);
	TestEqual(TEXT("Seed 0 initial state"), ZeroRng.GetState(), uint64(0ULL));
	TestEqual(TEXT("Seed 0 draw 1"), ZeroRng.NextUInt64(), uint64(0xE220A8397B1DCDAFULL));
	TestEqual(TEXT("Seed 0 state 1 == increment"), ZeroRng.GetState(), MurimRngTests::GSplitMixIncrement);
	TestEqual(TEXT("Seed 0 draw 2"), ZeroRng.NextUInt64(), uint64(0x6E789E6AA1B965F4ULL));
	TestEqual(TEXT("Seed 0 state 2"), ZeroRng.GetState(), uint64(0x3C6EF372FE94F82AULL));
	TestEqual(TEXT("Seed 0 draw 3"), ZeroRng.NextUInt64(), uint64(0x06C45D188009454FULL));
	TestEqual(TEXT("Seed 0 state 3"), ZeroRng.GetState(), uint64(0xDAA66D2C7DDF743FULL));

	// 3. Seed UINT64_MAX exercises uint64 modular wraparound of State += 0x9E3779B97F4A7C15ULL.
	const uint64 MaxU64 = std::numeric_limits<uint64>::max();
	FMurimRng MaxRng(MaxU64);
	TestEqual(TEXT("Seed UINT64_MAX initial state"), MaxRng.GetState(), MaxU64);
	TestEqual(TEXT("Seed UINT64_MAX draw 1"), MaxRng.NextUInt64(), uint64(0xE4D971771B652C20ULL));
	TestEqual(TEXT("Seed UINT64_MAX state 1 wraps cleanly"), MaxRng.GetState(), uint64(0x9E3779B97F4A7C14ULL));
	TestEqual(TEXT("Seed UINT64_MAX draw 2"), MaxRng.NextUInt64(), uint64(0xE99FF867DBF682C9ULL));

	// Exact wrap-to-zero boundary on State += GSplitMixIncrement.
	MaxRng.Reset(0ULL - MurimRngTests::GSplitMixIncrement);
	const uint64 ZeroStateDraw = MaxRng.NextUInt64();
	TestEqual(TEXT("State wraps to exact 0ULL"), MaxRng.GetState(), uint64(0ULL));
	TestEqual(TEXT("Zero post-increment state hashes to 0ULL"), ZeroStateDraw, uint64(0ULL));

	// 4. Reset rewinds deterministically on default, 0ULL, and UINT64_MAX seeds; distinct seeds diverge immediately.
	DefaultRng.Reset(20260101ULL);
	FMurimRng FreshRng(20260101ULL);
	TestEqual(TEXT("Reset restores exact state"), DefaultRng.GetState(), FreshRng.GetState());
	for (int32 Step = 0; Step < 16; ++Step)
	{
		TestEqual(TEXT("Reset replays identical stream"), DefaultRng.NextUInt64(), FreshRng.NextUInt64());
	}
	DefaultRng.Reset(0ULL);
	TestEqual(TEXT("Reset(0ULL) matches fresh zero-seeded RNG"), DefaultRng.NextUInt64(), FMurimRng(0ULL).NextUInt64());
	DefaultRng.Reset(MaxU64);
	TestEqual(TEXT("Reset(UINT64_MAX) matches fresh max-seeded RNG"), DefaultRng.NextUInt64(),
	          FMurimRng(MaxU64).NextUInt64());

	FMurimRng SeedA(1ULL);
	FMurimRng SeedB(2ULL);
	TestTrue(TEXT("Distinct seeds diverge on first draw"), SeedA.NextUInt64() != SeedB.NextUInt64());

	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimRngDoubleAndIntRangeTest, "MurimCore.Rng.NextDouble01AndNextIntRangeEdges",
                                 MurimRngTests::GRngTestFlags)

bool FMurimRngDoubleAndIntRangeTest::RunTest(const FString& Parameters)
{
	constexpr double Scale53 = 1.0 / 9007199254740992.0;

	// 1. NextDouble01 bit-exact formula (NextUInt64() >> 11) * 2^-53, state advance, and [0, 1) bounds.
	FMurimRng DblRng(0ULL);
	FMurimRng RefRng(0ULL);
	bool bSawLow = false;
	bool bSawHigh = false;
	for (int32 Step = 0; Step < 256; ++Step)
	{
		const uint64 StateBefore = DblRng.GetState();
		const double Value = DblRng.NextDouble01();
		const uint64 RefU64 = RefRng.NextUInt64();
		const double Expected = static_cast<double>(RefU64 >> 11) * Scale53;

		TestEqual(TEXT("NextDouble01 advances state by SplitMix increment"), DblRng.GetState(),
		          StateBefore + MurimRngTests::GSplitMixIncrement);
		TestEqual(TEXT("NextDouble01 exact (u >> 11) * 2^-53"), Value, Expected, 0.0);
		TestTrue(TEXT("NextDouble01 finite and in [0, 1)"), FMath::IsFinite(Value) && Value >= 0.0 && Value < 1.0);
		if (Value < 0.25)
		{
			bSawLow = true;
		}
		if (Value > 0.75)
		{
			bSawHigh = true;
		}
	}
	TestTrue(TEXT("NextDouble01 spans lower quartile"), bSawLow);
	TestTrue(TEXT("NextDouble01 spans upper quartile"), bSawHigh);

	// Determinism replay on default seed, plus UINT64_MAX & exact zero-hash edge cases.
	FMurimRng DblReplayA(20260101ULL);
	FMurimRng DblReplayB(20260101ULL);
	for (int32 Step = 0; Step < 16; ++Step)
	{
		TestEqual(TEXT("NextDouble01 deterministic replay"), DblReplayA.NextDouble01(), DblReplayB.NextDouble01(), 0.0);
	}
	FMurimRng ZeroHashDblRng(0ULL - MurimRngTests::GSplitMixIncrement);
	TestEqual(TEXT("NextDouble01 zero-hash state yields exact 0.0"), ZeroHashDblRng.NextDouble01(), 0.0, 0.0);
	FMurimRng MaxSeedDblRng(std::numeric_limits<uint64>::max());
	const double MaxSeedVal = MaxSeedDblRng.NextDouble01();
	TestTrue(TEXT("NextDouble01 UINT64_MAX seed finite and in [0, 1)"),
	         FMath::IsFinite(MaxSeedVal) && MaxSeedVal >= 0.0 && MaxSeedVal < 1.0);

	// 2. NextIntRange degenerate (Min == Max) and inverted (Max < Min) return MinInclusive without advancing state.
	FMurimRng EdgeRng(20260101ULL);
	const uint64 InitialState = EdgeRng.GetState();
	TestEqual(TEXT("NextIntRange Min==Max positive"), EdgeRng.NextIntRange(7, 7), 7);
	TestEqual(TEXT("NextIntRange Min==Max zero"), EdgeRng.NextIntRange(0, 0), 0);
	TestEqual(TEXT("NextIntRange Min==Max negative"), EdgeRng.NextIntRange(-42, -42), -42);
	TestEqual(TEXT("NextIntRange Min==Max INT32_MIN"), EdgeRng.NextIntRange(MIN_int32, MIN_int32), MIN_int32);
	TestEqual(TEXT("NextIntRange Min==Max INT32_MAX"), EdgeRng.NextIntRange(MAX_int32, MAX_int32), MAX_int32);
	TestEqual(TEXT("NextIntRange Max<Min positive"), EdgeRng.NextIntRange(10, 5), 10);
	TestEqual(TEXT("NextIntRange Max<Min negative"), EdgeRng.NextIntRange(-2, -10), -2);
	TestEqual(TEXT("NextIntRange Max<Min extremes"), EdgeRng.NextIntRange(MAX_int32, MIN_int32), MAX_int32);
	TestEqual(TEXT("NextIntRange degenerate/inverted does not advance state"), EdgeRng.GetState(), InitialState);

	// 3. Small inclusive range [0, 3]: hits every endpoint and never leaves bounds.
	FMurimRng SmallRng(20260101ULL);
	bool SeenSmall[4] = {false, false, false, false};
	for (int32 Step = 0; Step < 256; ++Step)
	{
		const int32 V = SmallRng.NextIntRange(0, 3);
		TestTrue(TEXT("NextIntRange [0,3] in bounds"), V >= 0 && V <= 3);
		if (V >= 0 && V <= 3)
		{
			SeenSmall[V] = true;
		}
	}
	TestTrue(TEXT("NextIntRange [0,3] hits all 4 values"),
	         SeenSmall[0] && SeenSmall[1] && SeenSmall[2] && SeenSmall[3]);

	// 4. Negative inclusive range [-5, -2]: hits both endpoints and interior values.
	FMurimRng NegRng(99ULL);
	bool SeenNeg[4] = {false, false, false, false};
	for (int32 Step = 0; Step < 256; ++Step)
	{
		const int32 V = NegRng.NextIntRange(-5, -2);
		TestTrue(TEXT("NextIntRange [-5,-2] in bounds"), V >= -5 && V <= -2);
		if (V >= -5 && V <= -2)
		{
			SeenNeg[V + 5] = true;
		}
	}
	TestTrue(TEXT("NextIntRange [-5,-2] hits all 4 values"), SeenNeg[0] && SeenNeg[1] && SeenNeg[2] && SeenNeg[3]);

	// 5. Exact modulo mapping for crossing-zero range [-10, 20].
	FMurimRng ExactRng(12345ULL);
	FMurimRng ExactRef(12345ULL);
	for (int32 Step = 0; Step < 64; ++Step)
	{
		const int32 Actual = ExactRng.NextIntRange(-10, 20);
		const int32 Expected = static_cast<int32>(-10LL + static_cast<int64>(ExactRef.NextUInt64() % 31ULL));
		TestEqual(TEXT("NextIntRange [-10,20] exact mapping"), Actual, Expected);
	}

	// 6. Full 32-bit range [INT32_MIN, INT32_MAX] verifies 64-bit Span without int32 overflow.
	FMurimRng WideRng(777ULL);
	FMurimRng WideRef(777ULL);
	bool bSawWideNeg = false;
	bool bSawWidePos = false;
	for (int32 Step = 0; Step < 64; ++Step)
	{
		const int32 Actual = WideRng.NextIntRange(MIN_int32, MAX_int32);
		const uint64 FullSpan = 4294967296ULL;
		const int32 Expected =
		    static_cast<int32>(static_cast<int64>(MIN_int32) + static_cast<int64>(WideRef.NextUInt64() % FullSpan));
		TestEqual(TEXT("NextIntRange [INT32_MIN, INT32_MAX] exact 64-bit span"), Actual, Expected);
		if (Actual < 0)
		{
			bSawWideNeg = true;
		}
		if (Actual > 0)
		{
			bSawWidePos = true;
		}
	}
	TestTrue(TEXT("NextIntRange wide range produces negative values"), bSawWideNeg);
	TestTrue(TEXT("NextIntRange wide range produces positive values"), bSawWidePos);

	return !HasAnyErrors();
}

#endif

#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimResidentAttentionModel.h"
#include "MurimResidentGazeModel.h"
#include "MurimResidentValidator.h"
#include <limits>

/** The standing residents without an engine (v0.4.0): lids, eyes, head, attention and data. */
namespace MurimResidentTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr int32 Rates[] = {30, 60, 120};
constexpr int32 People = 24;
constexpr double EyeAsideCm = 3.2;

/** What a camera would count: every stretch of frames with a moving or shut lid. */
struct FBlinks
{
	TArray<double> StartsSec;
	TArray<double> LengthsSec;
	TArray<double> Peaks;
	TArray<double> CloseSec;
	TArray<double> OpenSec;
};

FBlinks WatchLids(uint64 Seed, double Dt, double Seconds)
{
	FMurimResidentGazeModel Model(Seed);
	FBlinks Out;
	double Before = 0.0;
	double PeakAt = 0.0;
	for (int32 Frame = 1; Frame <= FMath::RoundToInt32(Seconds / Dt); ++Frame)
	{
		const double Now = Model.Step(Dt, FMurimResidentGazeInput{}).Blink;
		if (Now > 0.0 && Before <= 0.0)
		{
			Out.StartsSec.Add((Frame - 1) * Dt);
			Out.Peaks.Add(0.0);
			Out.LengthsSec.Add(0.0);
			Out.CloseSec.Add(0.0);
			Out.OpenSec.Add(0.0);
		}
		if (Now > 0.0 && Now > Out.Peaks.Last())
		{
			Out.Peaks.Last() = Now;
			PeakAt = Frame * Dt;
			Out.CloseSec.Last() = PeakAt - Out.StartsSec.Last();
		}
		if (Now <= 0.0 && Before > 0.0)
		{
			Out.LengthsSec.Last() = Frame * Dt - Out.StartsSec.Last();
			Out.OpenSec.Last() = Frame * Dt - PeakAt;
		}
		Before = Now;
	}
	return Out;
}

FMurimResidentGazeInput LookingAt(double YawDeg, double PitchDeg, double Cm)
{
	FMurimResidentGazeInput Input;
	Input.bHasTarget = true;
	Input.TargetYawDeg = YawDeg;
	Input.TargetPitchDeg = PitchDeg;
	Input.TargetCm = Cm;
	return Input;
}

FVector WayOf(double YawDeg, double PitchDeg)
{
	return FRotator(PitchDeg, YawDeg, 0.0).Vector();
}

double AngleBetween(const FVector& A, const FVector& B)
{
	return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(A.GetSafeNormal() | B.GetSafeNormal(), -1.0, 1.0)));
}

/** Where each eye points in body space, worked out here from the head and the eye angles and nothing else. */
struct FLines
{
	FVector From[2];
	FVector Way[2];

	FLines(const FMurimResidentGazeInput& Input, const FMurimResidentGazePose& Pose)
	{
		const FRotator Head(Input.StancePitchDeg + Pose.HeadPitchDeg, Input.StanceYawDeg + Pose.HeadYawDeg, 0.0);
		From[0] = Head.RotateVector(FVector(0.0, -EyeAsideCm, 0.0));
		From[1] = Head.RotateVector(FVector(0.0, EyeAsideCm, 0.0));
		Way[0] = Head.RotateVector(WayOf(Pose.Eyes.Left.YawDeg, Pose.Eyes.Left.PitchDeg));
		Way[1] = Head.RotateVector(WayOf(Pose.Eyes.Right.YawDeg, Pose.Eyes.Right.PitchDeg));
	}

	double WorstMissDeg(const FVector& PlaceCm) const
	{
		return FMath::Max(AngleBetween(Way[0], PlaceCm - From[0]), AngleBetween(Way[1], PlaceCm - From[1]));
	}
	/** How far the two lines pass each other, or the distance between the eyes if they never come nearer. */
	double GapCm() const
	{
		const FVector Across = FVector::CrossProduct(Way[0], Way[1]);
		const FVector Apart = From[1] - From[0];
		const double Meets = FVector::CrossProduct(Apart, Way[1]) | Across; // Ahead of the face or behind it
		return Meets > 0.0 ? FMath::Abs(Apart | Across.GetSafeNormal()) : Apart.Size();
	}
};

bool IsWithinRange(const FMurimResidentEyePair& Eyes, const FMurimResidentLookLimits& Limits)
{
	constexpr double Hair = 1e-6;
	const auto Fits = [&](const FMurimResidentEyeAngles& Eye, double LeftMost, double RightMost)
	{
		return Eye.YawDeg >= -LeftMost - Hair && Eye.YawDeg <= RightMost + Hair &&
		       Eye.PitchDeg <= Limits.UpDeg + Hair && Eye.PitchDeg >= -Limits.DownDeg - Hair;
	};
	return Fits(Eyes.Left, Limits.OutDeg, Limits.InDeg) && Fits(Eyes.Right, Limits.InDeg, Limits.OutDeg);
}

FMurimResidentSpec MakeResident(int32 Id)
{
	FMurimResidentSpec Out;
	Out.Id = Id;
	Out.Key = FMurimResidentsConfig::KeyOf(Id);
	Out.District = TEXT("D1");
	Out.Place = TEXT("By the quay");
	Out.FeetCm = FMurimVec3{100.0 * Id, 0.0, 200.0};
	return Out;
}

FMurimResidentsConfig MakeCast()
{
	FMurimResidentsConfig Out;
	for (int32 Id = 1; Id <= People; ++Id)
	{
		Out.Residents.Add(MakeResident(Id));
	}
	return Out;
}
} // namespace MurimResidentTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentBlinkTest, "Murim.Core.Residents.Blink.T-CORE-40", MurimResidentTest::Flags)
bool FMurimResidentBlinkTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	for (const int32 Rate : Rates)
	{
		const double Dt = 1.0 / Rate;
		int32 Fewest = MAX_int32;
		int32 Most = 0;
		double Shortest = 1.0;
		double Longest = 0.0;
		bool bAllShut = true;
		bool bCloseFaster = true;
		for (uint64 Seed = 1; Seed <= People; ++Seed)
		{
			const FBlinks Seen = WatchLids(Seed, Dt, 301.0);
			for (int32 Minute = 0; Minute < 5; ++Minute)
			{
				const int32 Count = Seen.StartsSec.FilterByPredicate([Minute](double At)
				                                                     { return At >= 60.0 * Minute && At < 60.0 * (Minute + 1); })
				                        .Num();
				Fewest = FMath::Min(Fewest, Count);
				Most = FMath::Max(Most, Count);
			}
			for (int32 Index = 0; Index + 1 < Seen.StartsSec.Num(); ++Index)
			{
				Shortest = FMath::Min(Shortest, Seen.LengthsSec[Index]);
				Longest = FMath::Max(Longest, Seen.LengthsSec[Index]);
				bAllShut &= Seen.Peaks[Index] == 1.0;
				bCloseFaster &= Seen.CloseSec[Index] < Seen.OpenSec[Index];
			}
		}
		const FString At = FString::Printf(TEXT("T-CORE-40 at %d fps: "), Rate);
		TestTrue(At + FString::Printf(TEXT("%d to %d blinks in any minute"), Fewest, Most), Fewest >= 8 && Most <= 24);
		TestTrue(At + FString::Printf(TEXT("%.3f to %.3f s each"), Shortest, Longest), Shortest >= 0.2 && Longest <= 0.4);
		TestTrue(At + TEXT("every blink shuts completely"), bAllShut);
		TestTrue(At + TEXT("lids close faster than they open"), bCloseFaster);
	}
	const FBlinks Slow = WatchLids(5, 0.1, 120.0);
	bool bShown = !Slow.Peaks.IsEmpty();
	for (int32 Index = 0; Index + 1 < Slow.Peaks.Num(); ++Index)
	{
		bShown &= Slow.Peaks[Index] == 1.0;
	}
	TestTrue(TEXT("T-CORE-40 a frame longer than the shut moment still shows it"), bShown);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLidWeightTest, "Murim.Core.Residents.LidWeight.T-CORE-40", MurimResidentTest::Flags)
bool FMurimResidentLidWeightTest::RunTest(const FString&)
{
	double Before = -1.0;
	bool bOnlyRises = true;
	for (double Blink = 0.0; Blink <= 1.0; Blink += 0.01)
	{
		const double Weight = MurimResidentEyes::LidWeight(Blink);
		bOnlyRises &= Weight > Before;
		Before = Weight;
	}
	TestTrue(TEXT("T-CORE-40 the lid only ever goes down while it shuts"), bOnlyRises);
	TestTrue(TEXT("T-CORE-40 half shut stays half, and shut is pressed 12 percent past the shape"),
	         MurimResidentEyes::LidWeight(0.0) == 0.0 && MurimResidentEyes::LidWeight(0.5) == 0.5 &&
	             FMath::IsNearlyEqual(MurimResidentEyes::LidWeight(1.0), 1.12, 1e-9) &&
	             MurimResidentEyes::LidWeight(3.0) == MurimResidentEyes::LidWeight(1.0));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentRhythmTest, "Murim.Core.Residents.Rhythm.T-CORE-40", MurimResidentTest::Flags)
bool FMurimResidentRhythmTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	TArray<TArray<double>> Starts;
	for (uint64 Seed = 1; Seed <= People; ++Seed)
	{
		Starts.Add(WatchLids(Seed, 1.0 / 60.0, 120.0).StartsSec);
	}
	TestTrue(TEXT("T-CORE-40 the same seed has the same rhythm"),
	         Starts[6] == WatchLids(7, 1.0 / 60.0, 120.0).StartsSec);
	for (const TArray<double>& Person : Starts)
	{
		if (Person.Num() < 8)
		{
			AddError(FString::Printf(TEXT("T-CORE-40 somebody blinks only %d times in two minutes"), Person.Num()));
			return false;
		}
	}
	double MostShared = 0.0;
	for (int32 A = 0; A < Starts.Num(); ++A)
	{
		for (int32 B = A + 1; B < Starts.Num(); ++B)
		{
			const int32 Shared = Starts[A]
			                         .FilterByPredicate([&](double At)
			                                            { return Starts[B].ContainsByPredicate([At](double Other)
			                                                                                   { return FMath::Abs(At - Other) < 0.1; }); })
			                         .Num();
			MostShared = FMath::Max(MostShared, static_cast<double>(Shared) / Starts[A].Num());
		}
	}
	TestTrue(FString::Printf(TEXT("T-CORE-40 no two people blink together: at most %.0f%% shared"), MostShared * 100.0),
	         MostShared < 0.35);

	// Uneven gaps, not a metronome
	double Least = 100.0;
	double Most = 0.0;
	for (int32 Index = 1; Index < Starts[0].Num(); ++Index)
	{
		Least = FMath::Min(Least, Starts[0][Index] - Starts[0][Index - 1]);
		Most = FMath::Max(Most, Starts[0][Index] - Starts[0][Index - 1]);
	}
	TestTrue(FString::Printf(TEXT("T-CORE-40 gaps from %.1f to %.1f s"), Least, Most), Most > 1.5 * Least);

	// A pause in the middle of a blink holds everything, and no number breaks it
	FMurimResidentGazeModel Model(3);
	const auto IsMidway = [&Model]() { return Model.GetPose().Blink >= 0.3 && Model.GetPose().Blink < 1.0; };
	for (int32 Wait = 0; Wait < 120 * 60 && !IsMidway(); ++Wait)
	{
		Model.Step(1.0 / 120.0, FMurimResidentGazeInput{});
	}
	if (!TestTrue(TEXT("T-CORE-40 caught in the middle of a blink"), IsMidway()))
	{
		return false;
	}
	const FMurimResidentGazePose Before = Model.GetPose();
	for (const double Still : {0.0, -1.0, std::numeric_limits<double>::quiet_NaN()})
	{
		Model.Step(Still, LookingAt(40.0, 5.0, 200.0));
	}
	TestTrue(TEXT("T-CORE-40 a pause holds lids, eyes and head"),
	         Before.Blink == Model.GetPose().Blink && Before.LookYawDeg == Model.GetPose().LookYawDeg &&
	             Before.HeadYawDeg == Model.GetPose().HeadYawDeg);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLookTest, "Murim.Core.Residents.Look.T-CORE-41", MurimResidentTest::Flags)
bool FMurimResidentLookTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	for (const int32 Rate : Rates)
	{
		const double Dt = 1.0 / Rate;
		double LeastLead = 1.0;
		double MostLead = 0.0;
		double WorstAfterMiss = 0.0;
		double WorstEnd = 0.0;
		for (uint64 Seed = 1; Seed <= People; ++Seed)
		{
			FMurimResidentGazeModel Model(Seed);
			const FMurimResidentGazeInput Target = LookingAt(Seed % 2 ? 24.0 : -24.0, 4.0, 300.0);
			const FVector Place = WayOf(Target.TargetYawDeg, Target.TargetPitchDeg) * Target.TargetCm;
			Model.Step(Dt, FMurimResidentGazeInput{});
			const double HeadAtRest = Model.GetPose().HeadYawDeg;
			double EyesAt = -1.0;
			double HeadAt = -1.0;
			for (double Now = Dt; Now < 3.0; Now += Dt)
			{
				const FMurimResidentGazePose& Pose = Model.Step(Dt, Target);
				EyesAt = EyesAt < 0.0 && FMath::Abs(Pose.LookYawDeg) > 3.0 ? Now : EyesAt;
				HeadAt = HeadAt < 0.0 && FMath::Abs(Pose.HeadYawDeg - HeadAtRest) > 0.2 ? Now : HeadAt;
				// The target is inside the eyes' own range, so once they have jumped they never leave it
				WorstAfterMiss = Now > 0.2 ? FMath::Max(WorstAfterMiss, FLines(Target, Pose).WorstMissDeg(Place))
				                           : WorstAfterMiss;
			}
			LeastLead = FMath::Min(LeastLead, HeadAt - EyesAt);
			MostLead = FMath::Max(MostLead, HeadAt - EyesAt);
			WorstEnd = FMath::Max(WorstEnd, FMath::Abs(Model.GetPose().Eyes.Left.YawDeg));
		}
		const FString At = FString::Printf(TEXT("T-CORE-41 at %d fps: "), Rate);
		TestTrue(At + FString::Printf(TEXT("the head starts %.3f to %.3f s after the eyes"), LeastLead, MostLead),
		         LeastLead >= 0.05 && MostLead <= 0.3);
		TestTrue(At + FString::Printf(TEXT("the look stays within %.2f deg while the head arrives"), WorstAfterMiss),
		         WorstAfterMiss < 1.5);
		TestTrue(At + FString::Printf(TEXT("the eyes have turned back to %.1f deg"), WorstEnd), WorstEnd < 14.0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentLimitsTest, "Murim.Core.Residents.Limits.T-CORE-41", MurimResidentTest::Flags)
bool FMurimResidentLimitsTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	constexpr double MostEyeDegPerSec = 700.0; // The widest glances of real eyes
	constexpr double MostHeadDegPerSec = 200.0;
	for (const int32 Rate : Rates)
	{
		const double Dt = 1.0 / Rate;
		bool bInside = true;
		double Eye = 0.0;
		double Head = 0.0;
		for (uint64 Seed = 1; Seed <= People; ++Seed)
		{
			FMurimResidentGazeModel Model(Seed);
			FMurimResidentGazeInput Input;
			Input.StancePitchDeg = Seed % 3 ? -30.0 : 0.0;
			Input.StanceYawDeg = Seed % 4 ? 12.0 : -20.0;
			Model.Step(Dt, Input);
			for (int32 Frame = 0; Frame < 60 * Rate; ++Frame)
			{
				// She runs round them at 2 m and now and then is gone
				const double Now = Frame * Dt;
				Input.bHasTarget = FMath::Fmod(Now, 7.0) < 4.5;
				Input.TargetYawDeg = FRotator::NormalizeAxis(Now * (Seed % 2 ? 60.0 : 170.0));
				Input.TargetPitchDeg = 15.0 * FMath::Sin(Now);
				Input.TargetCm = 200.0;
				const FMurimResidentGazePose Old = Model.GetPose();
				const FMurimResidentGazePose& Pose = Model.Step(Dt, Input);
				bInside &= IsWithinRange(Pose.Eyes, Model.GetLimits()) &&
				           FMath::Abs(Pose.HeadYawDeg) <= FMurimResidentGazeModel::MostHeadYawDeg &&
				           FMath::Abs(Pose.HeadPitchDeg) <= FMurimResidentGazeModel::MostHeadPitchDeg;
				Eye = FMath::Max(Eye, AngleBetween(WayOf(Old.Eyes.Left.YawDeg, Old.Eyes.Left.PitchDeg),
				                                   WayOf(Pose.Eyes.Left.YawDeg, Pose.Eyes.Left.PitchDeg)));
				Head = FMath::Max(Head, FMath::Max(FMath::Abs(Pose.HeadYawDeg - Old.HeadYawDeg),
				                                   FMath::Abs(Pose.HeadPitchDeg - Old.HeadPitchDeg)));
			}
		}
		const FString At = FString::Printf(TEXT("T-CORE-41 at %d fps: "), Rate);
		TestTrue(At + TEXT("eyes and head keep their limits"), bInside);
		TestTrue(At + FString::Printf(TEXT("eyes at most %.0f deg/s"), Eye * Rate), Eye * Rate <= MostEyeDegPerSec);
		TestTrue(At + FString::Printf(TEXT("head at most %.0f deg/s"), Head * Rate), Head * Rate <= MostHeadDegPerSec);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentBehindTest, "Murim.Core.Residents.Behind.T-CORE-41", MurimResidentTest::Flags)
bool FMurimResidentBehindTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	constexpr double Dt = 1.0 / 60.0;
	FMurimResidentGazeModel Model(9);
	FMurimResidentGazeInput Input = LookingAt(60.0, 0.0, 250.0);
	for (int32 Frame = 0; Frame < 120; ++Frame)
	{
		Model.Step(Dt, Input);
	}
	TestTrue(TEXT("T-CORE-41 the head turns well round to 60 deg"), Model.GetPose().HeadYawDeg > 30.0);
	Input.TargetYawDeg = 150.0;
	double Furthest = 0.0;
	for (int32 Frame = 0; Frame < 180; ++Frame)
	{
		Model.Step(Dt, Input);
		Furthest = Frame > 90 ? FMath::Max(Furthest, FMath::Abs(Model.GetPose().HeadYawDeg)) : Furthest;
	}
	TestFalse(TEXT("T-CORE-41 nobody follows her round their back"), Model.GetPose().bFollowsTarget);
	TestTrue(FString::Printf(TEXT("T-CORE-41 the head returns to rest: %.1f deg"), Furthest), Furthest < 16.0);

	// Alone, the eyes keep mostly to the work
	int32 OnWork = 0;
	constexpr int32 Frames = 60 * 300;
	Input = FMurimResidentGazeInput{};
	Input.StancePitchDeg = -25.0;
	Input.StanceYawDeg = 10.0;
	Model.Reset(4, FMurimResidentLookLimits{});
	double Widest = 0.0;
	for (int32 Frame = 0; Frame < Frames; ++Frame)
	{
		const FMurimResidentGazePose& Pose = Model.Step(Dt, Input);
		const double Off = AngleBetween(WayOf(Pose.LookYawDeg, Pose.LookPitchDeg), WayOf(10.0, -25.0));
		OnWork += Off < 5.0 ? 1 : 0;
		Widest = FMath::Max(Widest, Off);
	}
	const double Share = static_cast<double>(OnWork) / Frames;
	TestTrue(FString::Printf(TEXT("T-CORE-41 %.0f%% of the time on the work, glances up to %.0f deg"), Share * 100.0, Widest),
	         Share > 0.6 && Share < 0.97 && Widest > 8.0 && Widest < 32.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentRatesTest, "Murim.Core.Residents.Rates.T-CORE-41", MurimResidentTest::Flags)
bool FMurimResidentRatesTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	double Worst = 0.0;
	for (uint64 Seed = 1; Seed <= People; ++Seed)
	{
		FMurimResidentGazeModel Models[] = {FMurimResidentGazeModel(Seed), FMurimResidentGazeModel(Seed),
		                                    FMurimResidentGazeModel(Seed)};
		for (int32 Frame = 0; Frame < 30 * 60; ++Frame)
		{
			const FMurimResidentGazeInput Input =
			    (Frame / 90) % 2 ? LookingAt(35.0, 5.0, 300.0) : FMurimResidentGazeInput{};
			for (int32 Which = 0; Which < 3; ++Which)
			{
				for (int32 Part = 0; Part < Rates[Which] / 30; ++Part)
				{
					Models[Which].Step(1.0 / Rates[Which], Input);
				}
			}
			for (int32 Which = 1; Which < 3; ++Which)
			{
				const FMurimResidentGazePose& A = Models[0].GetPose();
				const FMurimResidentGazePose& B = Models[Which].GetPose();
				Worst = FMath::Max(Worst, FMath::Max3(FMath::Abs(A.HeadYawDeg - B.HeadYawDeg),
				                                      FMath::Abs(A.LookYawDeg - B.LookYawDeg),
				                                      FMath::Abs(A.Blink - B.Blink)));
			}
		}
	}
	TestTrue(FString::Printf(TEXT("T-CORE-41 the same life at 30, 60 and 120 fps within %.4f"), Worst), Worst < 0.01);
	return true;
}

namespace MurimResidentTest
{
/** The hero passes in a straight line, across the view or along the shoulder. */
struct FPassing
{
	double ArriveSec = 0.0;  // From the first moment she is followed until the eyes are on her
	double WorstAfterDeg = 0.0; // From then on, whether or not the head has kept up
	double EndYawDeg = 0.0;

	FPassing(uint64 Seed, double CmPerSec, int32 Rate, bool bAcross)
	{
		constexpr double AsideCm = 150.0;
		const double Dt = 1.0 / Rate;
		FMurimResidentGazeModel Model(Seed);
		double FollowedSec = 0.0;
		bool bArrived = false;
		for (double Along = -900.0 + 0.02 * Seed * CmPerSec; Along < 900.0; Along += CmPerSec * Dt)
		{
			const FVector At = bAcross ? FVector(AsideCm, Along, 3.0) : FVector(-Along, AsideCm, 3.0);
			const FRotator Way = At.Rotation();
			FMurimResidentGazeInput Input = LookingAt(Way.Yaw, Way.Pitch, At.Size());
			Input.bHasTarget = At.Size() <= 800.0 && FMath::Abs(Way.Yaw) <= 75.0 && Model.CanReach(Input);
			const FMurimResidentGazePose& Pose = Model.Step(Dt, Input);
			if (!Pose.bFollowsTarget)
			{
				continue;
			}
			FollowedSec += Dt;
			const double Miss = FLines(Input, Pose).WorstMissDeg(At);
			ArriveSec = bArrived ? ArriveSec : FollowedSec;
			bArrived |= Miss < 0.5;
			WorstAfterDeg = bArrived ? FMath::Max(WorstAfterDeg, Miss) : WorstAfterDeg;
			EndYawDeg = Pose.HeadYawDeg;
		}
		ArriveSec = bArrived ? ArriveSec : 1000.0;
	}
};
} // namespace MurimResidentTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentPassingTest, "Murim.Core.Residents.Passing.T-CORE-41", MurimResidentTest::Flags)
bool FMurimResidentPassingTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	for (const bool bAcross : {true, false})
	{
		for (const double CmPerSec : {140.0, 380.0, 590.0})
		{
			double EndLeast = 1000.0;
			double EndMost = -1000.0;
			for (const int32 Rate : Rates)
			{
				double Arrive = 0.0;
				double Worst = 0.0;
				for (uint64 Seed = 1; Seed <= People; ++Seed)
				{
					const FPassing Seen(Seed, CmPerSec, Rate, bAcross);
					Arrive = FMath::Max(Arrive, Seen.ArriveSec);
					Worst = FMath::Max(Worst, Seen.WorstAfterDeg);
					EndLeast = Seed == 1 ? FMath::Min(EndLeast, Seen.EndYawDeg) : EndLeast;
					EndMost = Seed == 1 ? FMath::Max(EndMost, Seen.EndYawDeg) : EndMost;
				}
				const FString Said = FString::Printf(
				    TEXT("T-CORE-41 she passes %s at %.1f m/s, %d fps: eyes on her after %.2f s, then within %.2f deg"),
				    bAcross ? TEXT("across") : TEXT("alongside"), CmPerSec / 100.0, Rate, Arrive, Worst);
				AddInfo(Said);
				TestTrue(Said, Arrive <= 0.75 && Worst <= 1.5);
			}
			TestTrue(FString::Printf(TEXT("T-CORE-41 the head ends alike at every rate: %.1f to %.1f deg"), EndLeast, EndMost),
			         EndMost - EndLeast < 5.0);
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentMeetTest, "Murim.Core.Residents.Meet.T-CORE-42", MurimResidentTest::Flags)
bool FMurimResidentMeetTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	const FMurimResidentLookLimits Limits;
	double WorstMiss = 0.0;
	double WorstGap = 0.0;
	bool bInside = true;
	bool bNeverApart = true;
	for (double Yaw = -80.0; Yaw <= 80.0; Yaw += 5.0)
	{
		for (double Pitch = -35.0; Pitch <= 35.0; Pitch += 5.0)
		{
			for (const double Cm : {5.0, 25.0, 40.0, 80.0, 300.0, 800.0})
			{
				FMurimResidentGazeModel Model(2);
				const FMurimResidentGazeInput Input = LookingAt(Yaw, Pitch, Cm);
				const FMurimResidentGazePose Pose = Model.Hold(Input, 0.0);
				const FLines Lines(Input, Pose);
				bInside &= IsWithinRange(Pose.Eyes, Limits);
				WorstGap = FMath::Max(WorstGap, Lines.GapCm());
				bNeverApart &= Pose.Eyes.Left.YawDeg > Pose.Eyes.Right.YawDeg &&
				               AngleBetween(Lines.Way[0], Lines.Way[1]) < 9.3; // 6.4 cm at 40 cm
				const bool bReach = FMath::Abs(Yaw) <= 60.0 && FMath::Abs(Pitch) <= 30.0 && Cm >= 40.0;
				WorstMiss = bReach ? FMath::Max(WorstMiss, Lines.WorstMissDeg(WayOf(Yaw, Pitch) * Cm)) : WorstMiss;
			}
		}
	}
	TestTrue(FString::Printf(TEXT("T-CORE-42 both eyes within %.2f deg of the place"), WorstMiss), WorstMiss < 1.5);
	TestTrue(FString::Printf(TEXT("T-CORE-42 the lines of sight meet within %.2f cm, also at the limits"), WorstGap),
	         WorstGap < 0.5);
	TestTrue(TEXT("T-CORE-42 no eye leaves its range"), bInside);
	TestTrue(TEXT("T-CORE-42 eyes never turn apart, and turn in no further than for 40 cm"), bNeverApart);

	double WorstShape = 0.0;
	for (double Yaw = -30.0; Yaw <= 30.0; Yaw += 2.5)
	{
		for (double Pitch = -27.0; Pitch <= 24.0; Pitch += 3.0)
		{
			if (FMath::Square(Yaw / 30.0) + FMath::Square(Pitch / (Pitch > 0.0 ? 24.0 : 27.0)) > 1.0)
			{
				continue;
			}
			for (const bool bLeft : {true, false})
			{
				const FMurimResidentEyeAngles Got = MurimResidentEyes::AnglesOf(
				    MurimResidentEyes::WeightsFor(FMurimResidentEyeAngles{Yaw, Pitch}, bLeft, Limits), bLeft, Limits);
				WorstShape = FMath::Max(WorstShape, AngleBetween(WayOf(Yaw, Pitch), WayOf(Got.YawDeg, Got.PitchDeg)));
			}
		}
	}
	TestTrue(FString::Printf(TEXT("T-CORE-42 the straight shapes give the angle within %.3f deg"), WorstShape),
	         WorstShape < 0.1);
	const FMurimResidentLookWeights Full =
	    MurimResidentEyes::WeightsFor(FMurimResidentEyeAngles{-30.0, 0.0}, true, Limits);
	TestTrue(TEXT("T-CORE-42 the left eye turned fully to its left is a whole eyeLookOut"),
	         FMath::IsNearlyEqual(Full.Out, 1.0, 1e-3) && Full.In == 0.0);
	return true;
}

namespace MurimResidentTest
{
TArray<FMurimResidentSight> InARow(int32 Count, double FirstCm, double StepCm)
{
	TArray<FMurimResidentSight> Out;
	for (int32 Index = 0; Index < Count; ++Index)
	{
		Out.Add(FMurimResidentSight{FirstCm + StepCm * Index, 10.0, true});
	}
	return Out;
}
} // namespace MurimResidentTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentAttentionTest, "Murim.Core.Residents.Attention.T-CORE-43", MurimResidentTest::Flags)
bool FMurimResidentAttentionTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	constexpr double Dt = 0.1;
	const FMurimResidentAttentionConfig Config;
	FMurimResidentAttentionModel Model(Config);
	Model.Reset(8, 11);
	const TArray<FMurimResidentSight> Street = InARow(8, 200.0, 90.0);
	int32 MostAtOnce = 0;
	bool bOnlyNearest = true;
	TArray<double> LookSec;
	TArray<double> RestSec;
	double Since[3] = {};
	bool bWas[3] = {};
	for (double Now = 0.0; Now < 300.0; Now += Dt)
	{
		Model.Step(Dt, Street);
		MostAtOnce = FMath::Max(MostAtOnce, Model.CountLooking());
		for (int32 Index = 0; Index < 8; ++Index)
		{
			bOnlyNearest &= Index < 3 || !Model.IsLooking(Index);
			if (Index < 3 && Model.IsLooking(Index) != bWas[Index])
			{
				(bWas[Index] ? LookSec : RestSec).Add(Now - Since[Index]);
				bWas[Index] = !bWas[Index];
				Since[Index] = Now;
			}
		}
	}
	if (LookSec.Num() < 6 || RestSec.Num() < 6)
	{
		AddError(FString::Printf(TEXT("T-CORE-43 only %d looks and %d rests in five minutes"), LookSec.Num(), RestSec.Num()));
		return false;
	}
	RestSec.RemoveAt(0, 3); // Until the first look
	TestEqual(TEXT("T-CORE-43 at most three look at once"), MostAtOnce, 3);
	TestTrue(TEXT("T-CORE-43 only the nearest three ever look"), bOnlyNearest);
	TestTrue(FString::Printf(TEXT("T-CORE-43 each look lasts %.1f to %.1f s"), FMath::Min(LookSec), FMath::Max(LookSec)),
	         FMath::Min(LookSec) >= Config.LookMinSec - Dt && FMath::Max(LookSec) <= Config.LookMaxSec + 2.0 * Dt);
	TestTrue(FString::Printf(TEXT("T-CORE-43 and is followed by %.1f to %.1f s of rest"), FMath::Min(RestSec),
	                         FMath::Max(RestSec)),
	         FMath::Min(RestSec) >= Config.RestMinSec && FMath::Max(RestSec) <= Config.RestMaxSec + 1.5);
	TestTrue(TEXT("T-CORE-43 a hero who stays is looked at again"), LookSec.Num() > 30);

	// Whoever cannot see her does not look, and lets go at once
	TArray<FMurimResidentSight> Two = InARow(2, 300.0, 100.0);
	const auto LooksAfter = [&](const FMurimResidentSight& First)
	{
		Two[0] = First;
		Model.Reset(2, 5);
		bool bLooked = false;
		for (double Now = 0.0; Now < 10.0; Now += Dt)
		{
			Model.Step(Dt, Two);
			bLooked |= Model.IsLooking(0);
		}
		return bLooked;
	};
	TestTrue(TEXT("T-CORE-43 looks at 7.9 m"), LooksAfter({790.0, 0.0, true}));
	TestFalse(TEXT("T-CORE-43 not at 8.1 m"), LooksAfter({810.0, 0.0, true}));
	TestTrue(TEXT("T-CORE-43 looks at 74 deg"), LooksAfter({300.0, 74.0, true}));
	TestFalse(TEXT("T-CORE-43 not at 76 deg"), LooksAfter({300.0, 76.0, true}));
	TestFalse(TEXT("T-CORE-43 not through a wall"), LooksAfter({300.0, 0.0, false}));
	TestFalse(TEXT("T-CORE-43 not at a place that is no number"),
	          LooksAfter({std::numeric_limits<double>::quiet_NaN(), 0.0, true}));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentSwapTest, "Murim.Core.Residents.Swap.T-CORE-43", MurimResidentTest::Flags)
bool FMurimResidentSwapTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	constexpr double Dt = 0.1;
	FMurimResidentAttentionConfig One;
	One.MaxLookers = 1;
	One.LookMinSec = One.LookMaxSec = 30.0;
	FMurimResidentAttentionModel Model(One);
	Model.Reset(2, 3);
	TArray<FMurimResidentSight> Pair = InARow(2, 300.0, 30.0);
	for (int32 Step = 0; Step < 20; ++Step)
	{
		Model.Step(Dt, Pair);
	}
	TestTrue(TEXT("T-CORE-43 the nearer one looks"), Model.IsLooking(0) && !Model.IsLooking(1));
	bool bKept = true;
	for (int32 Step = 0; Step < 60; ++Step)
	{
		Pair[1].DistanceCm = Step % 2 ? 270.0 : 330.0; // Swaying about the same distance
		Model.Step(Dt, Pair);
		bKept &= Model.IsLooking(0) && !Model.IsLooking(1);
	}
	TestTrue(TEXT("T-CORE-43 nobody swaps over a step to the side"), bKept);
	Pair[1].DistanceCm = 150.0;
	for (int32 Step = 0; Step < 20; ++Step)
	{
		Model.Step(Dt, Pair);
	}
	TestTrue(TEXT("T-CORE-43 somebody clearly nearer takes over"), !Model.IsLooking(0) && Model.IsLooking(1));
	Model.Step(Dt, TArray<FMurimResidentSight>());
	TestEqual(TEXT("T-CORE-43 with nobody there nobody looks"), Model.CountLooking(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentRowsTest, "Murim.Core.Residents.Rows.T-ENG-60", MurimResidentTest::Flags)
bool FMurimResidentRowsTest::RunTest(const FString&)
{
	using namespace MurimResidentTest;
	FMurimResidentsConfig Good = MakeCast();
	FMurimConfigValidationResult Checked = MurimResidentValidator::ValidateResidents(Good);
	TestTrue(TEXT("T-ENG-60 a sound cast passes whole"),
	         Checked.bValid && Checked.Warnings.IsEmpty() && Good.Residents.Num() == People);

	using FBreak = TFunction<void(FMurimResidentSpec&)>;
	const TPair<const TCHAR*, FBreak> Breaks[] = {
	    {TEXT("key of somebody else"), [](FMurimResidentSpec& R) { R.Key = TEXT("Porter"); }},
	    {TEXT("path in the key"), [](FMurimResidentSpec& R) { R.Key = TEXT("../Dyer"); }},
	    {TEXT("district"), [](FMurimResidentSpec& R) { R.District = TEXT("D7"); }},
	    {TEXT("place"), [](FMurimResidentSpec& R) { R.Place.Reset(); }},
	    {TEXT("feet"), [](FMurimResidentSpec& R) { R.FeetCm.X = 1.0e6; }},
	    {TEXT("feet no number"), [](FMurimResidentSpec& R) { R.FeetCm.Z = std::numeric_limits<double>::quiet_NaN(); }},
	    {TEXT("yaw"), [](FMurimResidentSpec& R) { R.YawDeg = 999.0; }},
	    {TEXT("eyes swapped"), [](FMurimResidentSpec& R) { Swap(R.Eyes.LeftCm, R.Eyes.RightCm); }},
	    {TEXT("look angle"), [](FMurimResidentSpec& R) { R.Eyes.Look.InDeg = 0.0; }},
	};
	for (const TPair<const TCHAR*, FBreak>& Break : Breaks)
	{
		FMurimResidentsConfig Cast = MakeCast();
		Break.Value(Cast.Residents[6]);
		Checked = MurimResidentValidator::ValidateResidents(Cast);
		const bool bOnlyOne = Checked.bValid && Cast.Residents.Num() == People - 1 && Checked.Warnings.Num() == 1 &&
		                      Checked.Warnings[0].StartsWith(TEXT("07 Dyer"));
		TestTrue(FString::Printf(TEXT("T-ENG-60 bad %s leaves out the dyer alone and names them"), Break.Key), bOnlyOne);
	}
	FMurimResidentsConfig Twice = MakeCast();
	Twice.Residents[7] = Twice.Residents[6];
	Checked = MurimResidentValidator::ValidateResidents(Twice);
	TestTrue(TEXT("T-ENG-60 nobody stands twice"),
	         Twice.Residents.Num() == People - 1 && Checked.Warnings.Num() == 2 &&
	             Checked.Warnings.Contains(TEXT("07 Dyer: listed twice")) &&
	             Checked.Warnings.Contains(TEXT("08 Cook: not in the file")));
	FMurimResidentsConfig BadFirst = MakeCast();
	BadFirst.Residents[7] = BadFirst.Residents[6];
	BadFirst.Residents[6].Unreadable = TEXT("eyes");
	Checked = MurimResidentValidator::ValidateResidents(BadFirst);
	TestTrue(TEXT("T-ENG-60 a bad row before a good one is still named"),
	         BadFirst.Residents.Num() == People - 1 && Checked.Warnings.Contains(TEXT("07 Dyer: eyes")));
	FMurimResidentsConfig Many = MakeCast();
	Many.Residents.Add(MakeResident(1));
	TestFalse(TEXT("T-ENG-60 25 rows are refused"), MurimResidentValidator::ValidateResidents(Many).bValid);
	FMurimResidentsConfig Four = MakeCast();
	Four.Attention.MaxLookers = 4;
	Checked = MurimResidentValidator::ValidateResidents(Four);
	TestTrue(TEXT("T-ENG-60 four lookers fall back to three"),
	         Checked.bValid && Four.Attention.MaxLookers == 3 && Checked.Warnings.Num() == 1);
	return true;
}

#endif

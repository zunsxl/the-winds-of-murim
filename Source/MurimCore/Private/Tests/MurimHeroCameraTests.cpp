#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimHeroCameraModel.h"
#include <limits>

namespace MurimHeroCameraTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr double CameraTimeSteps[] = {1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0};
constexpr double HeroCm = 168.0;
constexpr double Wide = 16.0 / 9.0;
constexpr double UltraWide = 3440.0 / 1440.0;
constexpr double Tiny = 1e-6;

/** Where the hero appears, from the lens and nothing else. 0 to 1 across and up the picture. */
struct FFrame
{
	double Fill = 0.0;
	double CentreX = 0.0;
	double LevelCm = 0.0; // Level, from the lens to the hero's axis along the view
};

struct FScreenPoint
{
	double X = 0.0;
	double Y = 0.0;
};

FScreenPoint Project(const FMurimHeroCameraPose& Pose, const FMurimVec3& Point, double Aspect)
{
	const double Yaw = FMath::DegreesToRadians(Pose.YawDeg);
	const double Pitch = FMath::DegreesToRadians(Pose.PitchDeg);
	const FMurimVec3 To{Point.X - Pose.LensCm.X, Point.Y - Pose.LensCm.Y, Point.Z - Pose.LensCm.Z};
	const double Level = To.X * FMath::Cos(Yaw) + To.Y * FMath::Sin(Yaw);
	const double Across = -To.X * FMath::Sin(Yaw) + To.Y * FMath::Cos(Yaw);
	const double Depth = Level * FMath::Cos(Pitch) + To.Z * FMath::Sin(Pitch);
	const double Up = To.Z * FMath::Cos(Pitch) - Level * FMath::Sin(Pitch);
	const double TanUp = FMath::Tan(FMath::DegreesToRadians(Pose.FovDeg * 0.5)) / Wide;
	return FScreenPoint{0.5 + 0.5 * Across / (Depth * TanUp * Aspect), 0.5 + 0.5 * Up / (Depth * TanUp)};
}

FFrame FrameOf(const FMurimHeroCameraPose& Pose, const FMurimVec3& Feet, double Aspect = Wide)
{
	const double Yaw = FMath::DegreesToRadians(Pose.YawDeg);
	FFrame Frame;
	Frame.Fill = Project(Pose, FMurimVec3{Feet.X, Feet.Y, Feet.Z + HeroCm}, Aspect).Y - Project(Pose, Feet, Aspect).Y;
	Frame.CentreX = Project(Pose, FMurimVec3{Feet.X, Feet.Y, Feet.Z + HeroCm * 0.5}, Aspect).X;
	Frame.LevelCm = (Feet.X - Pose.LensCm.X) * FMath::Cos(Yaw) + (Feet.Y - Pose.LensCm.Y) * FMath::Sin(Yaw);
	return Frame;
}

/**
 * The share of the picture's height a hero fills, worked out from the baseline's own numbers and not from a pose. The
 * table's 56%, 49% and 78% are the same sum for a level lens. The 3 degree tilt makes it 54.5%, 48% and 76%.
 */
double WorkedOutFill(double DistanceCm, double LensHeightCm, double DownDeg)
{
	const double Down = FMath::DegreesToRadians(DownDeg);
	const double Head = FMath::Tan(FMath::Atan((HeroCm - LensHeightCm) / DistanceCm) + Down);
	const double Feet = FMath::Tan(FMath::Atan(LensHeightCm / DistanceCm) - Down);
	return (Head + Feet) / (2.0 * FMath::Tan(FMath::DegreesToRadians(46.7 * 0.5)));
}

double Gap(const FMurimVec3& A, const FMurimVec3& B)
{
	return FMath::Sqrt(FMath::Square(A.X - B.X) + FMath::Square(A.Y - B.Y) + FMath::Square(A.Z - B.Z));
}

/** Level distance between the lens and the hero's axis, whichever way the view points. */
double LensToAxis(const FMurimHeroCameraPose& Pose, const FMurimVec3& Feet)
{
	return Gap(Pose.LensCm, FMurimVec3{Feet.X, Feet.Y, Pose.LensCm.Z});
}

/** A hero in the open, or behind whatever ClearCm says. Runs along the view at yaw 0. */
struct FRig
{
	explicit FRig(double InDt) : Dt(InDt)
	{
		Model.Snap(Input.FeetCm, 0.0);
	}

	void SetGait(EMurimHeroGait Gait, double SpeedCmPerSec)
	{
		Braking = Gait == EMurimHeroGait::Idle ? Input.Motion.Gait : EMurimHeroGait::Idle;
		Input.Motion.Gait = Gait;
		Input.Motion.SpeedCmPerSec = SpeedCmPerSec;
		Input.Motion.VelocityCmPerSec = FMurimVec2{SpeedCmPerSec, 0.0};
		Input.Motion.Phase = SpeedCmPerSec > 0.0 ? EMurimHeroPhase::Steady : EMurimHeroPhase::Idle;
	}

	/** Eases to the speed as the hero does, over a quarter of a second. */
	const FMurimHeroCameraPose& Step()
	{
		const double Change = 2360.0 * Dt; // Full sprint in 0.25 s, quicker than hers
		SpeedNow += FMath::Clamp(Input.Motion.SpeedCmPerSec - SpeedNow, -Change, Change);
		Input.FeetCm.X += SpeedNow * Way * Dt;
		if (Braking != EMurimHeroGait::Idle)
		{
			// As the locomotion model reports it: the old gait until she stands
			Input.Motion.Gait = SpeedNow > 0.0 ? Braking : EMurimHeroGait::Idle;
			Input.Motion.Phase = SpeedNow > 0.0 ? EMurimHeroPhase::Stop : EMurimHeroPhase::Idle;
		}
		Model.Step(Dt, Input);
		Input.MouseDeltaXCounts = Input.MouseDeltaYCounts = 0.0;
		Input.bSwapShoulder = false;
		TimeSec += Dt;
		return Model.CommitResolved(ClearCm, -1.0);
	}

	void Run(double Seconds)
	{
		for (int32 Left = FMath::RoundToInt32(Seconds / Dt); Left > 0; --Left)
		{
			Step();
		}
	}

	const FMurimHeroCameraPose& Pose() const
	{
		return Model.GetPose();
	}

	FMurimHeroCameraModel Model;
	FMurimHeroCameraInput Input;
	double Dt = 1.0 / 60.0;
	double ClearCm = 1e6;
	double SpeedNow = 0.0;
	EMurimHeroGait Braking = EMurimHeroGait::Idle; // The gait she is stopping from
	double Way = 1.0;                              // 1 along the view, -1 toward the lens
	double TimeSec = 0.0;
};

void CheckNear(FAutomationTestBase& Test, const FString& What, double Actual, double Wanted, double Tolerance)
{
	Test.TestTrue(FString::Printf(TEXT("%s: %.4f, wanted %.4f within %.4f"), *What, Actual, Wanted, Tolerance),
	              FMath::Abs(Actual - Wanted) <= Tolerance);
}

FString AtStep(const TCHAR* What, double Dt)
{
	return FString::Printf(TEXT("%s at 1/%d s"), What, FMath::RoundToInt32(1.0 / Dt));
}
} // namespace MurimHeroCameraTest

// T-CORE-27: The framing table of docs/camera-baseline.md, measured by projecting a 168 cm hero.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraFramingT27Test, "MurimCore.HeroCamera.T_CORE_27_Framing",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraFramingT27Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	const double VerticalFov =
	    2.0 * FMath::RadiansToDegrees(FMath::Atan(FMath::Tan(FMath::DegreesToRadians(37.5)) / Wide));
	CheckNear(*this, TEXT("Height of a 75 degree lens"), VerticalFov, 46.7, 0.05);
	const double RestFill = WorkedOutFill(350.0, 160.0, 3.0);
	const double SprintFill = WorkedOutFill(400.0, 160.0, 3.0);
	const double RoomFill = WorkedOutFill(250.0, 150.0, 3.0);
	const TPair<EMurimHeroGait, double> Gaits[] = {
	    {EMurimHeroGait::Idle, 0.0}, {EMurimHeroGait::Walk, 140.0}, {EMurimHeroGait::Jog, 380.0}};
	for (const double Dt : CameraTimeSteps)
	{
		for (const TPair<EMurimHeroGait, double>& Gait : Gaits)
		{
			FRig Rig(Dt);
			Rig.SetGait(Gait.Key, Gait.Value);
			Rig.Run(3.0);
			const FFrame Frame = FrameOf(Rig.Pose(), Rig.Input.FeetCm);
			const FString Name = AtStep(*FString::Printf(TEXT("%.0f cm/s"), Gait.Value), Dt);
			CheckNear(*this, Name + TEXT(" distance"), Frame.LevelCm, 350.0, 5.0);
			CheckNear(*this, Name + TEXT(" fill"), Frame.Fill, RestFill, 0.02 * RestFill);
			CheckNear(*this, Name + TEXT(" centre"), Frame.CentreX, 0.36, 0.0072);
			CheckNear(*this, Name + TEXT(" centre 21:9"), FrameOf(Rig.Pose(), Rig.Input.FeetCm, UltraWide).CentreX,
			          0.394, 0.0079);
			CheckNear(*this, Name + TEXT(" lens height"), Rig.Pose().LensCm.Z, 160.0, 2.5);
			CheckNear(*this, Name + TEXT(" offset"), Rig.Pose().SideOffsetCm, 75.0, 0.1);
			CheckNear(*this, Name + TEXT(" tilt"), Rig.Pose().PitchDeg, -3.0, Tiny);
		}

		FRig Sprint(Dt);
		Sprint.SetGait(EMurimHeroGait::Sprint, 590.0);
		double Longest = 0.0;
		for (int32 Left = FMath::RoundToInt32(3.0 / Dt); Left > 0; --Left)
		{
			Longest = FMath::Max(Longest, FrameOf(Sprint.Step(), Sprint.Input.FeetCm).LevelCm);
		}
		const FFrame Running = FrameOf(Sprint.Pose(), Sprint.Input.FeetCm);
		TestTrue(AtStep(TEXT("Sprint is 4 m, and at most 1 m of trailing"), Dt),
		         Running.LevelCm >= 395.0 && Longest <= 500.0);
		CheckNear(*this, AtStep(TEXT("Sprint fill"), Dt), Running.Fill, SprintFill, 0.02 * SprintFill);
		TestTrue(AtStep(TEXT("Sprint never fills less than 39%"), Dt), Running.Fill >= 0.39);
		TestTrue(AtStep(TEXT("Sprint centred at 38 to 40%"), Dt), Running.CentreX >= 0.375 && Running.CentreX <= 0.405);

		FRig Room(Dt);
		Room.Input.Space.bIndoors = true;
		Room.Run(3.0);
		const FFrame Inside = FrameOf(Room.Pose(), Room.Input.FeetCm);
		CheckNear(*this, AtStep(TEXT("Room distance"), Dt), Inside.LevelCm, 250.0, 5.0);
		CheckNear(*this, AtStep(TEXT("Room fill"), Dt), Inside.Fill, RoomFill, 0.02 * RoomFill);
		CheckNear(*this, AtStep(TEXT("Room lens height"), Dt), Room.Pose().LensCm.Z, 150.0, 3.5);
		CheckNear(*this, AtStep(TEXT("Room tilt"), Dt), Room.Pose().PitchDeg, -3.0, Tiny);
		CheckNear(*this, AtStep(TEXT("Room centre"), Dt), Inside.CentreX, 0.41, 0.0082);
		// Worked out as the table was, since it gives no room figure for 21:9
		const double RoomUltra =
		    0.5 - 35.0 / (2.0 * 250.0 * FMath::Tan(FMath::DegreesToRadians(46.7 * 0.5)) * UltraWide);
		CheckNear(*this, AtStep(TEXT("Room centre 21:9"), Dt),
		          FrameOf(Room.Pose(), Room.Input.FeetCm, UltraWide).CentreX, RoomUltra, 0.02 * RoomUltra);
		TestTrue(AtStep(TEXT("Room offset"), Dt), Room.Pose().SideOffsetCm <= 35.0 + Tiny);
	}
	return !HasAnyErrors();
}

// T-CORE-28: The player is in charge. Look input lands whole on its own frame and nothing else turns the view.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraControlT28Test, "MurimCore.HeroCamera.T_CORE_28_Control",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraControlT28Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		FRig Rig(Dt);
		Rig.SetGait(EMurimHeroGait::Jog, 380.0);
		Rig.Input.Motion.FacingYawDeg = 70.0;
		Rig.Run(1.0);
		Rig.Input.MouseDeltaXCounts = 100.0;
		Rig.Input.MouseDeltaYCounts = 100.0;
		Rig.Step();
		CheckNear(*this, AtStep(TEXT("Yaw on the same frame"), Dt), Rig.Pose().YawDeg, 14.0, Tiny);
		CheckNear(*this, AtStep(TEXT("Tilt on the same frame"), Dt), Rig.Pose().PitchDeg, -17.0, Tiny);
		CheckNear(*this, AtStep(TEXT("The hero does not swing across the frame"), Dt),
		          Project(Rig.Pose(), Rig.Pose().PivotCm, Wide).X, 0.5, 1e-3);

		// Hands off: every gait, a stop, a room and a flight, with the hero facing elsewhere. Not one bit may change
		const FMurimHeroCameraPose Left = Rig.Pose();
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Sprint, EMurimHeroGait::Idle})
		{
			Rig.SetGait(Gait, static_cast<double>(Gait) * 190.0);
			Rig.Input.Space.bIndoors = Gait == EMurimHeroGait::Walk;
			Rig.Input.Space.StairDescent = Gait == EMurimHeroGait::Sprint ? 1.0 : 0.0;
			int32 Changed = 0;
			for (int32 Frames = FMath::RoundToInt32(4.0 / Dt); Frames > 0; --Frames)
			{
				const FMurimHeroCameraPose& Pose = Rig.Step();
				Changed += Pose.YawDeg != Left.YawDeg || Pose.PitchDeg != Left.PitchDeg || Pose.FovDeg != Left.FovDeg ||
				                   Pose.bAutoTurning
				               ? 1
				               : 0;
			}
			TestEqual(AtStep(TEXT("Frames in which the view or the lens changed without input"), Dt), Changed, 0);
		}

		Rig.Input.MouseDeltaYCounts = 1e5;
		TestEqual(TEXT("70 degrees down"), Rig.Step().PitchDeg, -70.0);
		Rig.Input.MouseDeltaYCounts = -1e5;
		TestEqual(TEXT("50 degrees up"), Rig.Step().PitchDeg, 50.0);
		FMurimHeroCameraOptions Inverted;
		Inverted.bInvertLookY = true;
		Inverted.Sensitivity = 2.0;
		Inverted.FovDeg = 200.0;
		Rig.Model.SetOptions(Inverted);
		Rig.Input.MouseDeltaYCounts = -10.0;
		CheckNear(*this, TEXT("Inverted at double sensitivity"), Rig.Step().PitchDeg, 47.2, 1e-4);
		TestEqual(TEXT("Widest lens"), Rig.Pose().FovDeg, 95.0);
	}
	return !HasAnyErrors();
}

// T-CORE-28: Recentring, when asked for, waits, turns gently and gives way to the mouse.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraRecenterT28Test, "MurimCore.HeroCamera.T_CORE_28_MouseWins",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraRecenterT28Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	TestFalse(TEXT("Recentring is off by default"), FMurimHeroCameraOptions{}.bRecenter);
	for (const double Dt : CameraTimeSteps)
	{
		FRig Rig(Dt);
		FMurimHeroCameraOptions Options;
		Options.bRecenter = true;
		Rig.Model.SetOptions(Options);
		Rig.SetGait(EMurimHeroGait::Jog, 380.0);
		Rig.Input.Motion.FacingYawDeg = 90.0;
		Rig.Input.MouseDeltaXCounts = 1.0;
		Rig.Step();
		const double Looked = Rig.Pose().YawDeg;
		const double From = Rig.TimeSec;
		while (!Rig.Pose().bAutoTurning && Rig.TimeSec < 5.0)
		{
			Rig.Step();
		}
		CheckNear(*this, AtStep(TEXT("Waits after the last look input"), Dt), Rig.TimeSec - From, 1.5, Dt + Tiny);
		CheckNear(*this, AtStep(TEXT("Did not turn while waiting"), Dt), Rig.Pose().YawDeg, Looked, 0.1);
		double Fastest = 0.0;
		for (int32 Left = FMath::RoundToInt32(1.0 / Dt); Left > 0; --Left)
		{
			const double Before = Rig.Pose().YawDeg;
			Fastest = FMath::Max(Fastest, (Rig.Step().YawDeg - Before) / Dt);
		}
		TestTrue(AtStep(TEXT("Turns gently"), Dt), Fastest > 10.0 && Fastest <= 45.0 + 1e-3);
		const double Turned = Rig.Pose().YawDeg;
		Rig.Input.MouseDeltaXCounts = -10.0;
		Rig.Step();
		TestFalse(AtStep(TEXT("Look input stops the turn"), Dt), Rig.Pose().bAutoTurning);
		CheckNear(*this, AtStep(TEXT("Only the mouse moved the view"), Dt), Rig.Pose().YawDeg, Turned - 1.4, Tiny);
		Rig.Run(8.0);
		CheckNear(*this, AtStep(TEXT("Ends behind the hero"), Dt), Rig.Pose().YawDeg, 90.0, 0.1);
		TestFalse(AtStep(TEXT("and rests there"), Dt), Rig.Pose().bAutoTurning);
		CheckNear(*this, AtStep(TEXT("without tilting"), Dt), Rig.Pose().PitchDeg, -3.0, Tiny);
	}
	return !HasAnyErrors();
}

// T-CORE-29: Changes of distance take 0.6 to 0.8 s, wait before reversing, and do not pump with stop and start.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraPumpingT29Test, "MurimCore.HeroCamera.T_CORE_29_DistanceAndPumping",
                                 MurimHeroCameraTest::Flags)

namespace MurimHeroCameraTest
{
/** Counts how often a distance turns round, ignoring wobble inside the slack. */
struct FReversals
{
	void Add(double Value)
	{
		if (Direction >= 0 && Value > Extreme)
		{
			Extreme = Value;
			Direction = Value > First + Slack ? 1 : Direction;
		}
		else if (Direction <= 0 && Value < Extreme)
		{
			Extreme = Value;
			Direction = Value < First - Slack ? -1 : Direction;
		}
		else if (Direction != 0 && FMath::Abs(Value - Extreme) > Slack)
		{
			Direction = -Direction;
			Extreme = Value;
			++Count;
			OutToIn += Direction < 0 ? 1 : 0;
		}
	}

	double Slack = 1.0;
	double First = 350.0;
	double Extreme = 350.0;
	int32 Direction = 0;
	int32 Count = 0;
	int32 OutToIn = 0;
};

/** Ten short sprints to and fro. The most turns of the distance from one stop to the next, with 2 cm of slack. */
int32 WorstStopOfBursts(double Dt, EMurimHeroGait Gait, double Speed, double BurstSec, bool bToAndFro)
{
	FRig Rig(Dt);
	Rig.Run(0.5);
	int32 Worst = 0;
	FReversals Turns;
	for (int32 Cycle = 0; Cycle < 10; ++Cycle)
	{
		Rig.Way = bToAndFro && Cycle % 2 ? -1.0 : 1.0;
		for (const bool bRun : {true, false})
		{
			Rig.SetGait(bRun ? Gait : EMurimHeroGait::Idle, bRun ? Speed : 0.0);
			if (!bRun)
			{
				Turns = FReversals{};
				Turns.Slack = 2.0;
				Turns.First = Turns.Extreme = FrameOf(Rig.Pose(), Rig.Input.FeetCm).LevelCm;
			}
			for (int32 Left = FMath::RoundToInt32(BurstSec / Dt); Left > 0; --Left)
			{
				Turns.Add(FrameOf(Rig.Step(), Rig.Input.FeetCm).LevelCm);
				Worst = Cycle > 0 || !bRun ? FMath::Max(Worst, Turns.Count) : 0;
			}
		}
	}
	return Worst;
}

/** Ten stops and starts. Returns the turns of the real distance from lens to hero. */
FReversals StopAndStart(double Dt, EMurimHeroGait Gait, double Speed, double RunSec, double RestSec, bool bIndoors)
{
	FRig Rig(Dt);
	Rig.Input.Space.bIndoors = bIndoors;
	Rig.Run(0.5);
	FReversals Turns;
	Turns.First = Turns.Extreme = FrameOf(Rig.Pose(), Rig.Input.FeetCm).LevelCm;
	for (int32 Cycle = 0; Cycle < 10; ++Cycle)
	{
		for (const bool bRun : {true, false})
		{
			Rig.SetGait(bRun ? Gait : EMurimHeroGait::Idle, bRun ? Speed : 0.0);
			for (int32 Left = FMath::RoundToInt32((bRun ? RunSec : RestSec) / Dt); Left > 0; --Left)
			{
				Turns.Add(FrameOf(Rig.Step(), Rig.Input.FeetCm).LevelCm);
			}
		}
	}
	return Turns;
}
} // namespace MurimHeroCameraTest

bool FMurimHeroCameraPumpingT29Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		FRig Rig(Dt);
		Rig.Run(1.0);
		Rig.SetGait(EMurimHeroGait::Sprint, 590.0);
		const double Pressed = Rig.TimeSec;
		while (Rig.Step().DistanceCm < 400.0 - 0.01 && Rig.TimeSec < 5.0)
		{
		}
		const double Took = Rig.TimeSec - Pressed;
		TestTrue(AtStep(*FString::Printf(TEXT("Reaches 4 m in 0.6 to 0.8 s: %.3f"), Took), Dt),
		         Took >= 0.6 && Took <= 0.8);
		Rig.SetGait(EMurimHeroGait::Idle, 0.0);
		Rig.Run(0.5);
		CheckNear(*this, AtStep(TEXT("Holds for 0.5 s"), Dt), Rig.Pose().DistanceCm, 400.0, 0.1);
		Rig.Run(0.8);
		CheckNear(*this, AtStep(TEXT("Then comes back"), Dt), Rig.Pose().DistanceCm, 350.0, 0.1);

		// Turned round part way, out and then in: the distance stands still for the whole wait, then goes back
		FRig Turned(Dt);
		Turned.SetGait(EMurimHeroGait::Sprint, 590.0);
		Turned.Run(0.4);
		for (const bool bOut : {false, true})
		{
			Turned.SetGait(bOut ? EMurimHeroGait::Sprint : EMurimHeroGait::Idle, bOut ? 590.0 : 0.0);
			const double Stopped = Turned.Pose().DistanceCm;
			TestTrue(AtStep(TEXT("Caught part way"), Dt), Stopped > 355.0 && Stopped < 395.0);
			Turned.Run(0.5 - Dt);
			CheckNear(*this, AtStep(TEXT("Holds the present distance"), Dt), Turned.Pose().DistanceCm, Stopped, 0.01);
			Turned.Run(0.35);
			TestTrue(AtStep(TEXT("and then turns round"), Dt),
			         bOut ? Turned.Pose().DistanceCm > Stopped + 5.0 : Turned.Pose().DistanceCm < Stopped - 5.0);
		}
		for (const bool bToAndFro : {false, true})
		{
			TestTrue(AtStep(TEXT("Jog bursts turn the distance once per stop at most"), Dt),
			         WorstStopOfBursts(Dt, EMurimHeroGait::Jog, 380.0, 0.7, bToAndFro) <= 1);
			TestTrue(AtStep(TEXT("Sprint bursts turn the distance once per stop at most"), Dt),
			         WorstStopOfBursts(Dt, EMurimHeroGait::Sprint, 590.0, 0.8, bToAndFro) <= 1);
		}
		for (const bool bIndoors : {false, true})
		{
			const FReversals Jog = StopAndStart(Dt, EMurimHeroGait::Jog, 380.0, 1.0, 1.0, bIndoors);
			TestTrue(AtStep(*FString::Printf(TEXT("Ten jogs come back %d times"), Jog.OutToIn), Dt), Jog.OutToIn <= 10);
			const FReversals Sprint = StopAndStart(Dt, EMurimHeroGait::Sprint, 590.0, 2.0, 2.0, bIndoors);
			TestTrue(AtStep(*FString::Printf(TEXT("Ten sprints come back %d times"), Sprint.OutToIn), Dt),
			         Sprint.OutToIn <= 10);
			AddInfo(AtStep(*FString::Printf(TEXT("%s: all turns, jog %d, sprint %d"),
			                                bIndoors ? TEXT("Room") : TEXT("Open"), Jog.Count, Sprint.Count),
			               Dt));
		}

		// Stops shorter than the wait leave the view out where it is
		FRig Quick(Dt);
		Quick.SetGait(EMurimHeroGait::Sprint, 590.0);
		Quick.Run(1.5);
		for (int32 Cycle = 0; Cycle < 10; ++Cycle)
		{
			Quick.SetGait(EMurimHeroGait::Idle, 0.0);
			Quick.Run(0.4);
			Quick.SetGait(EMurimHeroGait::Sprint, 590.0);
			Quick.Run(0.4);
			CheckNear(*this, AtStep(TEXT("Quick stops do not move the view"), Dt), Quick.Pose().DistanceCm, 400.0, 0.1);
		}
	}
	return !HasAnyErrors();
}

// T-CORE-30: Walls, the fade, the 6 m limit, stairs and the shoulder.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraWallsT30Test, "MurimCore.HeroCamera.T_CORE_30_WallsAndFade",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraWallsT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		FRig Rig(Dt);
		Rig.Run(1.0);
		const double Open = Rig.Pose().DistanceCm;
		Rig.ClearCm = 180.0;
		Rig.Step();
		CheckNear(*this, AtStep(TEXT("Pulls in on the frame it is blocked"), Dt),
		          Gap(Rig.Pose().LensCm, Rig.Pose().FollowPointCm), 180.0, 1e-3);
		TestTrue(AtStep(TEXT("Says so"), Dt), Rig.Pose().bPulledIn);
		Rig.Run(1.0);
		const double Held = Rig.Pose().DistanceCm;
		Rig.ClearCm = 1e6;
		Rig.Step();
		const double Cleared = Rig.TimeSec;
		Rig.Run(0.2);
		CheckNear(*this, AtStep(TEXT("Waits 0.2 s"), Dt), Rig.Pose().DistanceCm, Held, 0.5);
		while (Rig.Pose().bPulledIn && Rig.TimeSec < 9.0)
		{
			Rig.Step();
		}
		CheckNear(*this, AtStep(TEXT("Returns over about 0.4 s"), Dt), Rig.TimeSec - Cleared - 0.2, 0.4, 0.05);
		CheckNear(*this, AtStep(TEXT("All the way"), Dt), Rig.Pose().DistanceCm, Open, 0.1);

		Rig.Input.Space.SideRoomCm = 80.0; // Half of a 1.6 m doorway
		Rig.Run(1.0);
		CheckNear(*this, AtStep(TEXT("The offset fits a doorway"), Dt), Rig.Pose().SideOffsetCm, 62.0, 0.5);
		Rig.Input.Space.SideRoomCm = 1000.0;

		Rig.ClearCm = 90.0;
		Rig.Run(1.0);
		CheckNear(*this, AtStep(TEXT("Close up the view is centred"), Dt), Rig.Pose().SideOffsetCm, 0.0, 0.1);
		CheckNear(*this, AtStep(TEXT("and raised toward the head"), Dt), Rig.Pose().FollowPointCm.Z, 158.0, 0.1);
		TestTrue(AtStep(TEXT("Fading at 0.9 m"), Dt), Rig.Pose().HeroOpacity < 1.0 && Rig.Pose().HeroOpacity > 0.0);
		double Last = 1.0;
		for (double Clear = 120.0; Clear >= 0.0; Clear -= 5.0)
		{
			Rig.ClearCm = Clear;
			const FMurimHeroCameraPose& Pose = Rig.Step();
			const double ToAxis = LensToAxis(Pose, Rig.Input.FeetCm);
			TestTrue(AtStep(TEXT("Nearer is fainter"), Dt), Pose.HeroOpacity <= Last + Tiny);
			TestTrue(AtStep(TEXT("Solid beyond 1 m"), Dt), ToAxis < 100.0 || Pose.HeroOpacity == 1.0);
			TestTrue(AtStep(TEXT("Gone before the lens is in the head"), Dt), ToAxis > 45.0 || Pose.HeroOpacity == 0.0);
			Last = Pose.HeroOpacity;
		}
	}
	return !HasAnyErrors();
}

// T-CORE-30: Never past 6 m, trailing, offset and the longest setting included. Stairs and the shoulder stay smooth.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraLimitsT30Test, "MurimCore.HeroCamera.T_CORE_30_LimitStairShoulder",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraLimitsT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		FMurimHeroCameraConfig Slow; // The laziest follow point and the longest distance that the data may ask for
		Slow.FollowLateralLagSec = 0.2;
		Slow.Sprint.DistanceCm = 500.0;
		FRig Far(Dt);
		Far.Model.Configure(Slow);
		FMurimHeroCameraOptions Longest;
		Longest.DistanceScale = 9.0;
		Far.Model.SetOptions(Longest);
		TestEqual(TEXT("The distance setting is limited"), Far.Model.GetOptions().DistanceScale, 1.25);
		Far.SetGait(EMurimHeroGait::Sprint, 590.0);
		double Most = 0.0;
		for (int32 Frame = 0; Frame < FMath::RoundToInt32(6.0 / Dt); ++Frame)
		{
			Far.Input.MouseDeltaYCounts = 300.0 * Dt * FMath::Sin(Far.TimeSec);
			Most = FMath::Max(Most, LensToAxis(Far.Step(), Far.Input.FeetCm));
		}
		TestTrue(AtStep(*FString::Printf(TEXT("Farthest %.1f cm"), Most), Dt), Most > 550.0 && Most <= 600.0 + 0.1);

		FRig Stair(Dt);
		Stair.Run(1.0);
		Stair.Input.Space.StairDescent = 1.0;
		double Jump = 0.0;
		for (int32 Left = FMath::RoundToInt32(1.5 / Dt); Left > 0; --Left)
		{
			const FMurimVec3 Before = Stair.Pose().LensCm;
			Jump = FMath::Max(Jump, Gap(Stair.Step().LensCm, Before) / Dt);
		}
		TestTrue(AtStep(*FString::Printf(TEXT("Shortened to %.0f cm"), Stair.Pose().DistanceCm), Dt),
		         Stair.Pose().DistanceCm < 260.0);
		TestTrue(AtStep(TEXT("Raised"), Dt),
		         Stair.Pose().FollowPointCm.Z > 149.0); // More would sink her in the picture
		TestTrue(AtStep(*FString::Printf(TEXT("Smooth, %.0f cm/s at most"), Jump), Dt), Jump < 300.0);
		CheckNear(*this, AtStep(TEXT("Never tilted"), Dt), Stair.Pose().PitchDeg, -3.0, Tiny);
		// The median flight, 17.9 cm up for 29.5 cm along. Its nosings run half a riser above the hero's own feet
		const FMurimHeroCameraPose& Pose = Stair.Pose();
		const double Slope = 17.9 / 29.5;
		const double Nosing = 0.5 * 17.9 + Pose.DistanceCm * Slope;
		TestTrue(AtStep(TEXT("The 18 cm probe clears the treads"), Dt),
		         (Pose.LensCm.Z - Nosing) / FMath::Sqrt(1.0 + Slope * Slope) >= 18.0);

		FRig Swap(Dt);
		Swap.Run(1.0);
		Swap.Input.bSwapShoulder = true;
		Swap.Step();
		CheckNear(*this, AtStep(TEXT("Nothing jumps on the press"), Dt), Swap.Pose().SideOffsetCm, 75.0, 10.0);
		Swap.Run(0.225);
		TestTrue(AtStep(TEXT("Halfway"), Dt), FMath::Abs(Swap.Pose().SideOffsetCm) < 25.0);
		Swap.Run(0.3);
		CheckNear(*this, AtStep(TEXT("On the left shoulder"), Dt), Swap.Pose().SideOffsetCm, -75.0, 0.1);
		CheckNear(*this, AtStep(TEXT("Mirrored in the frame"), Dt), FrameOf(Swap.Pose(), Swap.Input.FeetCm).CentreX,
		          0.64, 0.0128);
		TestTrue(TEXT("Remembered in the options"), Swap.Model.GetOptions().bLeftShoulder);
		Swap.Model.Snap(Swap.Input.FeetCm, 0.0);
		CheckNear(*this, AtStep(TEXT("and after a cut"), Dt), Swap.Pose().SideOffsetCm, -75.0, 0.1);
	}
	return !HasAnyErrors();
}

namespace MurimHeroCameraTest
{
/** An upright wall, seen from above. */
struct FWall
{
	double X = 0.0;
	double Y = 0.0;
	double HalfX = 0.0;
	double HalfY = 0.0;

	double GapTo(double AtX, double AtY) const
	{
		const double OutX = FMath::Abs(AtX - X) - HalfX;
		const double OutY = FMath::Abs(AtY - Y) - HalfY;
		if (OutX < 0.0 && OutY < 0.0)
		{
			return FMath::Max(OutX, OutY);
		}
		return FMath::Sqrt(FMath::Square(FMath::Max(OutX, 0.0)) + FMath::Square(FMath::Max(OutY, 0.0)));
	}
};

/** What an 18 cm probe finds clear from the follow point toward the lens, and a metre past it. */
double SweepTo(const FWall& Wall, const FMurimVec3& Follow, const FMurimVec3& Lens)
{
	const double Whole = Gap(Follow, Lens);
	double At = 0.0;
	while (At < Whole + 100.0)
	{
		const double Share = At / Whole;
		const double Room =
		    Wall.GapTo(Follow.X + (Lens.X - Follow.X) * Share, Follow.Y + (Lens.Y - Follow.Y) * Share) - 18.0;
		if (Room < 0.001)
		{
			return At;
		}
		At += FMath::Max(Room, 0.001);
	}
	return At;
}

/** A lens that has moved out of clutter at rest, and a player who then turns the view beside a wall. */
struct FTurnCase
{
	const TCHAR* Name;
	double AskedCm; // What the rest search asks for. The model may allow less
	double TurnDeg;
	double TurnSec;
	FWall Wall;
};

struct FTurnResult
{
	double NearestShare = 1e6; // Of the distance to her that a wall alone would leave, or of 150 cm. 1 is allowed
	double WallGapCm = 1e6;    // Lens to wall. The probe leaves 18
	double AwayStepCm = 0.0;   // Largest step of the lens away from her in one frame, beyond a wall's own return
	double MovedCm = 0.0;      // By how much she was moved at rest
};

FTurnResult TurnBesideWall(const FTurnCase& Case, double Dt)
{
	FMurimHeroCameraModel Model;
	FMurimHeroCameraInput Input;
	Model.Snap(Input.FeetCm, 0.0);
	FTurnResult Result;
	double Turned = 0.0;
	double LastLens = 350.0;
	double LastWall = 350.0;
	for (int32 Frame = 1; Frame <= FMath::RoundToInt32(3.0 / Dt); ++Frame)
	{
		const bool bTurning = Frame * Dt > 1.5 + 1e-6 && FMath::Abs(Turned) < FMath::Abs(Case.TurnDeg) - 1e-6;
		const double Step = bTurning ? Case.TurnDeg * Dt / Case.TurnSec : 0.0;
		const double Left = Case.TurnDeg - Turned;
		const double Turn = FMath::Abs(Step) < FMath::Abs(Left) ? Step : Left;
		Turned += bTurning ? Turn : 0.0;
		Input.MouseDeltaXCounts = bTurning ? Turn / 0.14 : 0.0;
		Input.Space.ClutterNudgeCm = Frame * Dt <= 1.5 + 1e-6 ? Case.AskedCm : 0.0;
		const FMurimHeroCameraPose& Proposed = Model.Step(Dt, Input);
		const FMurimHeroCameraPose& Pose =
		    Model.CommitResolved(SweepTo(Case.Wall, Proposed.FollowPointCm, Proposed.WallLensCm), -1.0);

		const double Yaw = FMath::DegreesToRadians(Pose.YawDeg);
		const auto Behind = [&](const FMurimVec3& Lens)
		{ return -Lens.X * FMath::Cos(Yaw) - Lens.Y * FMath::Sin(Yaw); };
		const double Allowed = FMath::Min(150.0, Behind(Pose.WallLensCm));
		Result.NearestShare = FMath::Min(Result.NearestShare, Behind(Pose.LensCm) / Allowed);
		Result.WallGapCm = FMath::Min(Result.WallGapCm, Case.Wall.GapTo(Pose.LensCm.X, Pose.LensCm.Y));
		const double ToLens = Gap(Pose.LensCm, Pose.FollowPointCm);
		const double ToWall = Gap(Pose.WallLensCm, Pose.FollowPointCm);
		Result.AwayStepCm =
		    FMath::Max(Result.AwayStepCm, ToLens - LastLens - (Frame > 1 ? FMath::Max(0.0, ToWall - LastWall) : 1e6));
		Result.MovedCm = FMath::Max(Result.MovedCm, FMath::Abs(Pose.NudgeCm));
		LastLens = ToLens;
		LastWall = ToWall;
	}
	return Result;
}
} // namespace MurimHeroCameraTest

// T-CORE-30: A lens at rest in clutter waits and glides out by 40 cm at most, and glides back. Never in one step.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraNudgeT30Test, "MurimCore.HeroCamera.T_CORE_30_OutOfClutter",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraNudgeT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		for (const double Asked : {-24.0, 32.0, -160.0, 116.0})
		{
			const double Nudge = FMath::Clamp(Asked, -40.0, 40.0);
			FRig Rig(Dt);
			Rig.Run(1.0);
			Rig.Input.Space.ClutterNudgeCm = Asked;
			Rig.Step(); // The place is known from the end of this frame
			double Fastest = 0.0;
			const auto Run = [&](double Seconds)
			{
				for (int32 Left = FMath::RoundToInt32(Seconds / Dt); Left > 0; --Left)
				{
					const FMurimVec3 Before = Rig.Pose().LensCm;
					Fastest = FMath::Max(Fastest, Gap(Before, Rig.Step().LensCm) / Dt);
				}
			};
			Run(0.2);
			CheckNear(*this, AtStep(TEXT("Waits 0.2 s"), Dt), Rig.Pose().DistanceCm, 350.0, 0.5);
			Run(0.4);
			CheckNear(*this, AtStep(TEXT("Out in 0.4 s, 40 cm at most"), Dt),
			          Gap(Rig.Pose().LensCm, Rig.Pose().WallLensCm), FMath::Abs(Nudge), 0.5);
			CheckNear(*this, AtStep(TEXT("She stays where she was in the picture"), Dt),
			          FrameOf(Rig.Pose(), Rig.Input.FeetCm).CentreX, 0.36, 0.0072);
			TestFalse(AtStep(TEXT("No wall did this"), Dt), Rig.Pose().bPulledIn);
			CheckNear(*this, AtStep(TEXT("The view keeps its tilt"), Dt), Rig.Pose().PitchDeg, -3.0, Tiny);
			Rig.Input.Space.ClutterNudgeCm = 0.0;
			Rig.Step();
			Run(0.6);
			CheckNear(*this, AtStep(TEXT("Back as usual"), Dt), Rig.Pose().DistanceCm, 350.0, 0.5);
			TestTrue(AtStep(*FString::Printf(TEXT("Under 15 cm a frame at 30 fps: %.0f cm/s"), Fastest), Dt),
			         Fastest <= 450.0);
		}
		// Asked for and withdrawn inside the wait, as when the lens only crosses something: nothing moves
		FRig Crossing(Dt);
		Crossing.Run(1.0);
		Crossing.Input.Space.ClutterNudgeCm = -32.0;
		Crossing.Run(0.15);
		Crossing.Input.Space.ClutterNudgeCm = 0.0;
		Crossing.Run(1.0);
		TestEqual(AtStep(TEXT("A short stay moves nothing"), Dt), Crossing.Pose().NudgeCm, 0.0);
	}
	return !HasAnyErrors();
}

// T-CORE-30: The view turns beside a wall while the lens is out of its place. It never passes her or the wall, and the
// move is never given back in one frame.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraNudgeWallsT30Test,
                                 "MurimCore.HeroCamera.T_CORE_30_ClutterBesideWalls", MurimHeroCameraTest::Flags)

bool FMurimHeroCameraNudgeWallsT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	const FWall NearWall{0.0, -120.0, 2000.0, 10.0};    // Its face 110 cm to her left
	const FWall WallEnd{-310.0, -210.0, 290.0, 10.0};   // 200 cm to her left, ending just behind her
	const FWall BesideMoved{-170.0, 140.0, 40.0, 20.0}; // A pier beside the lens that was moved nearer
	const FTurnCase Cases[] = {{TEXT("inward, wall at 110 cm, 0.15 s"), -160.0, 90.0, 0.15, NearWall},
	                           {TEXT("inward, wall at 110 cm, 0.30 s"), -160.0, 90.0, 0.30, NearWall},
	                           {TEXT("outward, wall end at 200 cm, 0.15 s"), 116.0, 90.0, 0.15, WallEnd},
	                           {TEXT("outward, wall end at 200 cm, 0.30 s"), 116.0, 90.0, 0.30, WallEnd},
	                           {TEXT("inward, wall end beside it, 20 degrees"), -160.0, -20.0, 0.15, BesideMoved}};
	for (const double Dt : CameraTimeSteps)
	{
		for (const FTurnCase& Case : Cases)
		{
			const FTurnResult Result = TurnBesideWall(Case, Dt);
			const FString Name = AtStep(Case.Name, Dt);
			TestTrue(Name + FString::Printf(TEXT(": the lens was moved, by %.0f cm"), Result.MovedCm),
			         Result.MovedCm > 39.0 && Result.MovedCm <= 40.0 + Tiny);
			TestTrue(Name +
			             FString::Printf(TEXT(": never nearer to her than allowed, share %.2f"), Result.NearestShare),
			         Result.NearestShare >= 0.99);
			TestTrue(Name + FString::Printf(TEXT(": %.1f cm from the wall at least"), Result.WallGapCm),
			         Result.WallGapCm >= 17.5);
			TestTrue(Name + FString::Printf(TEXT(": the lens goes back out by %.1f cm in a frame at most"),
			                                Result.AwayStepCm),
			         Result.AwayStepCm <= 15.0);
		}
	}
	return !HasAnyErrors();
}

// T-CORE-30: Close up, the view is raised and centred, and that alone can free the way over a counter or past a post.
// It must not take it back while the usual way is blocked, or it would go in and out for ever. Once that is free, the
// usual framing returns.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraLoopT30Test, "MurimCore.HeroCamera.T_CORE_30_NoPumpingAtRest",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraLoopT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	const auto OverCounter = [](const FMurimVec3& Follow, const FMurimVec3&)
	{ return Follow.Z < 150.0 ? 90.0 : 1e6; }; // Its top only stops the lower way
	const auto PastPost = [](const FMurimVec3& Follow, const FMurimVec3& Lens)
	{ return FMath::Abs(Lens.Y - Follow.Y) > 12.0 ? 90.0 : 1e6; }; // Only the way aside meets it
	for (const double Dt : CameraTimeSteps)
	{
		for (const bool bCounter : {true, false})
		{
			FMurimHeroCameraModel Model;
			FMurimHeroCameraInput Input;
			Input.Space.bIndoors = true;
			Model.Snap(Input.FeetCm, 0.0);
			double Low = 1e6;
			double High = 0.0;
			const auto Look = [&](bool bBlocked)
			{
				const FMurimHeroCameraPose& Proposed = Model.Step(Dt, Input);
				const auto Clear = [&](const FMurimVec3& Follow, const FMurimVec3& Lens)
				{
					return !bBlocked ? 1e6 : bCounter ? OverCounter(Follow, Lens) : PastPost(Follow, Lens);
				};
				return Model
				    .CommitResolved(Clear(Proposed.FollowPointCm, Proposed.WallLensCm),
				                    Clear(Proposed.UsualFollowCm, Proposed.UsualLensCm))
				    .DistanceCm;
			};
			for (int32 Frame = 1; Frame <= FMath::RoundToInt32(8.0 / Dt); ++Frame)
			{
				const double Distance = Look(true);
				if (Frame * Dt > 2.0)
				{
					Low = FMath::Min(Low, Distance);
					High = FMath::Max(High, Distance);
				}
			}
			const FString Name = AtStep(bCounter ? TEXT("Behind a counter") : TEXT("Beside a post"), Dt);
			TestTrue(Name + FString::Printf(TEXT(": %.0f to %.0f cm"), Low, High), High - Low < 1.0);
			TestTrue(Name + TEXT(": the view got out"), High > 249.0);
			for (int32 Frame = 1; Frame <= FMath::RoundToInt32(3.0 / Dt); ++Frame)
			{
				Input.FeetCm.X += FMath::Min(100.0 * Dt, 60.0 - Input.FeetCm.X);
				Look(false);
			}
			CheckNear(*this, Name + TEXT(": usual height once she has moved on"), Model.GetPose().FollowPointCm.Z,
			          140.0, 0.5);
			CheckNear(*this, Name + TEXT(": and usual offset"), Model.GetPose().SideOffsetCm, 35.0, 0.5);
		}
	}
	return !HasAnyErrors();
}

namespace MurimHeroCameraTest
{
/** Counts how often a view goes in and comes out again. Moves of up to 30 cm do not count. */
struct FStrokes
{
	int32 In = 0;
	double NearestCm = 1e6;
	double TurnCm = 0.0; // The farthest since it came out, or the nearest since it went in
	bool bOut = true;

	void Add(double DistanceCm)
	{
		NearestCm = FMath::Min(NearestCm, DistanceCm);
		TurnCm = bOut ? FMath::Max(TurnCm, DistanceCm) : FMath::Min(TurnCm, DistanceCm);
		if (FMath::Abs(DistanceCm - TurnCm) > 30.0)
		{
			In += bOut ? 1 : 0;
			bOut = !bOut;
			TurnCm = DistanceCm;
		}
	}
};

/** She stands or walks in front of a long low wall that is 80 cm behind her, and looks about. */
struct FLowWall
{
	FLowWall(double InTopCm, double InDt) : TopCm(InTopCm), Dt(InDt)
	{
		Model.Snap(Input.FeetCm, 0.0);
		Run(1.0);
		Strokes = FStrokes{};
	}

	double Clear(const FMurimVec3& From, const FMurimVec3& To) const
	{
		const double Whole = Gap(From, To);
		double At = 0.0;
		while (At < Whole)
		{
			const double Share = At / Whole;
			const double OutX = FMath::Abs(From.X + (To.X - From.X) * Share + 90.0) - 10.0;
			const double OutZ = From.Z + (To.Z - From.Z) * Share - TopCm;
			const double Room =
			    FMath::Sqrt(FMath::Square(FMath::Max(OutX, 0.0)) + FMath::Square(FMath::Max(OutZ, 0.0))) - 18.0;
			if (Room < 0.001)
			{
				return At;
			}
			At += FMath::Max(Room, 0.001);
		}
		return Whole;
	}

	void Run(double Seconds, double SpeedCmPerSec = 0.0, double TurnDegPerSec = 0.0, double TiltDegPerSec = 0.0)
	{
		// The world is asked 120 times a second at every frame rate, as the component does
		const int32 Looks = FMath::RoundToInt32(120.0 * Dt);
		for (int32 Left = FMath::RoundToInt32(Seconds / Dt); Left > 0; --Left)
		{
			for (int32 Look = 0; Look < Looks; ++Look)
			{
				Input.FeetCm.Y += SpeedCmPerSec * Dt / Looks;
				Input.MouseDeltaXCounts = TurnDegPerSec * Dt / Looks / 0.14;
				Input.MouseDeltaYCounts = -TiltDegPerSec * Dt / Looks / 0.14;
				const FMurimHeroCameraPose& Proposed = Model.Step(Dt / Looks, Input);
				Model.CommitResolved(Clear(Proposed.FollowPointCm, Proposed.WallLensCm),
				                     Clear(Proposed.UsualFollowCm, Proposed.UsualLensCm));
				Input.bSwapShoulder = false;
			}
			Strokes.Add(Model.GetPose().DistanceCm);
		}
	}

	double TopCm;
	double Dt;
	FMurimHeroCameraModel Model;
	FMurimHeroCameraInput Input;
	FStrokes Strokes;
};
} // namespace MurimHeroCameraTest

// T-CORE-30: "Never pump" (docs/camera-baseline.md) while she moves on beside what she sees over, and while the view
// turns before it. Looking up and level again, or changing the shoulder, brings the usual framing back.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraMovingT30Test, "MurimCore.HeroCamera.T_CORE_30_NoPumpingOnTheMove",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraMovingT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		for (const double Speed : {140.0, 380.0, 590.0})
		{
			FLowWall Walk(130.0, Dt);
			Walk.Run(4.0, Speed);
			TestEqual(AtStep(*FString::Printf(TEXT("Along a 130 cm wall at %.0f cm/s: goes in"), Speed), Dt),
			          Walk.Strokes.In, 0);
			TestTrue(AtStep(TEXT("and sees over it"), Dt), Walk.Model.GetPose().DistanceCm > 345.0);
		}
		for (const double Turn : {20.0, 45.0, 90.0})
		{
			FLowWall Stand(130.0, Dt);
			Stand.Run(120.0 / Turn, 0.0, Turn);
			Stand.Run(1.5);
			TestTrue(AtStep(*FString::Printf(TEXT("Turning before it at %.0f degrees a second: goes in %d times"), Turn,
			                                 Stand.Strokes.In),
			                Dt),
			         Stand.Strokes.In <= 1);
		}

		FLowWall Look(110.0, Dt);
		CheckNear(*this, AtStep(TEXT("Level over 110 cm"), Dt), Look.Model.GetPose().DistanceCm, 350.0, 0.5);
		Look.Run(0.5, 0.0, 0.0, 66.0);
		Look.Run(1.0);
		TestTrue(AtStep(TEXT("Looking up brings the lens close"), Dt), Look.Model.GetPose().DistanceCm < 100.0);
		Look.Run(0.5, 0.0, 0.0, -66.0);
		Look.Run(3.0);
		CheckNear(*this, AtStep(TEXT("Level again: usual height"), Dt), Look.Model.GetPose().FollowPointCm.Z, 140.0,
		          0.5);
		CheckNear(*this, AtStep(TEXT("and usual offset"), Dt), Look.Model.GetPose().SideOffsetCm, 75.0, 0.5);
		Look.Input.bSwapShoulder = true;
		Look.Run(3.0);
		CheckNear(*this, AtStep(TEXT("and the other shoulder"), Dt), Look.Model.GetPose().SideOffsetCm, -75.0, 0.5);

		FLowWall Held(130.0, Dt);
		Held.Input.bSwapShoulder = true;
		Held.Run(2.0);
		TestEqual(AtStep(TEXT("Swapping while the wall holds the view up: goes in"), Dt), Held.Strokes.In, 0);
		Held.Input.FeetCm.X += 1000.0;
		Held.Run(3.0);
		CheckNear(*this, AtStep(TEXT("away from it: the other shoulder"), Dt), Held.Model.GetPose().SideOffsetCm, -75.0,
		          0.5);
	}
	return !HasAnyErrors();
}

namespace MurimHeroCameraTest
{
/** A flight as the city builds it, and what a player sees of her on it. Heights are above the even line of the flight.
 */
struct FFlight
{
	const TCHAR* Name;
	double TreadCm;
	double RiseCm;
	bool bKneesFit; // At the level tilt a steeper flight leaves too little room behind her for them
};

struct FStairView
{
	double Head = 0.0; // Down the picture, 0 at its top. The lowest on the middle of the flight
	double Bent = 0.0; // The same with her head at 155 cm, as low as a run downstairs brings it
	double Knee = 0.0;
	double ClearCm = 1e6; // From the lens to the line of the nosings behind her
	double HighCm = 0.0;  // Lens above her feet, over the whole way
	double LowCm = 1e6;
	double HopCm = 0.0;  // Most that this changes in one frame
	double StepCm = 0.0; // The lens in one frame
};

double DownThePicture(const FMurimHeroCameraPose& Pose, const FMurimVec3& Feet, double HeightCm)
{
	return 1.0 - Project(Pose, FMurimVec3{Feet.X, Feet.Y, Feet.Z + HeightCm}, Wide).Y;
}

/** From level ground over 30 treads to level ground again. Way is 1 down and -1 up. */
FStairView TakeStairs(const FFlight& Flight, EMurimHeroGait Gait, double Way, double Dt)
{
	const int32 Kind = static_cast<int32>(Gait);
	const double Flat = Gait == EMurimHeroGait::Walk ? 140.0 : Gait == EMurimHeroGait::Jog ? 380.0 : 590.0;
	const double StepsPerSec = Gait == EMurimHeroGait::Walk ? 2.0 : Gait == EMurimHeroGait::Jog ? 3.0 : 3.75;
	const double OnStairs = Flight.TreadCm * Kind * StepsPerSec;
	const double Slope = Flight.RiseCm / Flight.TreadCm;
	const double Whole = 30.0 * Flight.TreadCm;
	FMurimHeroCameraModel Model;
	FMurimHeroCameraInput Input;
	Input.FeetCm.X = -800.0;
	Input.Motion.Gait = Gait;
	Model.Snap(Input.FeetCm, 0.0);
	FStairView View;
	FMurimVec3 LastLens = Model.GetPose().LensCm;
	double Speed = Flat;
	double LastAbove = LastLens.Z;
	while (Input.FeetCm.X < Whole + 800.0)
	{
		// Her legs know a flight 0.22 s before the first riser and take 0.3 s to change their stride, so she is still
		// fast on the first treads. The camera sees it 0.4 s ahead
		const double X = Input.FeetCm.X;
		const bool bStairs = X > -0.22 * Flat && X < Whole;
		const double Change = (Flat - OnStairs) / 0.3 * Dt;
		Speed += FMath::Clamp((bStairs ? OnStairs : Flat) - Speed, -Change, Change);
		Input.FeetCm.X = X + Speed * Dt;
		Input.FeetCm.Z = -Way * Slope * FMath::Clamp(Input.FeetCm.X, 0.0, Whole);
		Input.Motion.SpeedCmPerSec = Speed;
		Input.Motion.bStairs = bStairs;
		Input.Space.StairDescent = X > -0.4 * Flat && X < Whole && Way > 0.0 ? 1.0 : 0.0;
		Input.Space.StairTan = Slope;
		Model.Step(Dt, Input);
		const FMurimHeroCameraPose& Pose = Model.CommitResolved(1e6, -1.0);

		const double Above = Pose.LensCm.Z - Input.FeetCm.Z;
		View.HighCm = FMath::Max(View.HighCm, Above);
		View.LowCm = FMath::Min(View.LowCm, Above);
		View.HopCm = FMath::Max(View.HopCm, FMath::Abs(Above - LastAbove));
		View.StepCm = FMath::Max(View.StepCm, Gap(Pose.LensCm, LastLens));
		LastAbove = Above;
		LastLens = Pose.LensCm;
		if (Input.FeetCm.X > 0.6 * Whole && Input.FeetCm.X < Whole)
		{
			const double Nosing = 0.5 * Flight.RiseCm + (Input.FeetCm.X - Pose.LensCm.X) * Slope;
			View.Head = FMath::Max(View.Head, DownThePicture(Pose, Input.FeetCm, HeroCm));
			View.Bent = FMath::Max(View.Bent, DownThePicture(Pose, Input.FeetCm, 155.0));
			View.Knee = FMath::Max(View.Knee, DownThePicture(Pose, Input.FeetCm, 50.0));
			View.ClearCm = FMath::Min(View.ClearCm, (Above - Nosing) / FMath::Sqrt(1.0 + Slope * Slope));
		}
	}
	return View;
}
} // namespace MurimHeroCameraTest

// T-CORE-30: "Raise the follow point and shorten the distance smoothly" on the way down (docs/camera-baseline.md,
// Walls), and keep her in the picture: her head no lower than its middle, her knees in it, the treads behind her off
// the lens.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraStairFrameT30Test, "MurimCore.HeroCamera.T_CORE_30_FramedOnStairs",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraStairFrameT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	const FFlight Flights[] = {{TEXT("Gentle flight"), 44.0, 17.6, true},
	                           {TEXT("Median flight"), 32.0, 17.8, true},
	                           {TEXT("Steepest public flight"), 26.0, 17.9, false},
	                           {TEXT("Steepest flight indoors"), 25.0, 17.7, false}};
	const TPair<EMurimHeroGait, const TCHAR*> Gaits[] = {{EMurimHeroGait::Walk, TEXT("walk")},
	                                                     {EMurimHeroGait::Jog, TEXT("jog")},
	                                                     {EMurimHeroGait::Sprint, TEXT("sprint")}};
	for (const double Dt : CameraTimeSteps)
	{
		for (const FFlight& Flight : Flights)
		{
			for (const TPair<EMurimHeroGait, const TCHAR*>& Gait : Gaits)
			{
				const FString Name = AtStep(*FString::Printf(TEXT("%s, %s"), Flight.Name, Gait.Value), Dt);
				const FStairView Down = TakeStairs(Flight, Gait.Key, 1.0, Dt);
				TestTrue(Name + FString::Printf(TEXT(" down: head %.1f%% down the picture, %.1f%% when bent"),
				                                100.0 * Down.Head, 100.0 * Down.Bent),
				         Down.Head < 0.5 && Down.Bent < 0.5 && Down.Head > 0.3);
				TestTrue(Name + FString::Printf(TEXT(" down: knees at %.1f%%"), 100.0 * Down.Knee),
				         Down.Knee < (Flight.bKneesFit ? 1.0 : 1.15));
				TestTrue(Name + FString::Printf(TEXT(" down: %.1f cm from the nosings"), Down.ClearCm),
				         Down.ClearCm >= 18.0);
				TestTrue(Name + FString::Printf(TEXT(" down: lens %.0f to %.0f cm above her, by %.1f in a frame"),
				                                Down.LowCm, Down.HighCm, Down.HopCm),
				         Down.LowCm > 152.0 && Down.HighCm < 182.0 && Down.HopCm <= 200.0 * Dt);

				const FStairView Up = TakeStairs(Flight, Gait.Key, -1.0, Dt);
				TestTrue(Name + FString::Printf(TEXT(" up: head at %.1f%%"), 100.0 * Up.Head),
				         Up.Head > 0.38 && Up.Head < 0.43);
				TestTrue(Name + FString::Printf(TEXT(" up: lens %.0f to %.0f cm above her, by %.1f in a frame"),
				                                Up.LowCm, Up.HighCm, Up.HopCm),
				         Up.LowCm > 142.0 && Up.HighCm < 163.0 && Up.HopCm <= 200.0 * Dt);
				TestTrue(Name + FString::Printf(TEXT(": the lens moves %.1f cm in a frame at most"),
				                                FMath::Max(Down.StepCm, Up.StepCm)),
				         FMath::Max(Down.StepCm, Up.StepCm) <= 15.0 * FMath::Max(1.0, 60.0 * Dt));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-30: A player who tilts the view down on a flight gets the distance back that the treads then leave.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraStairTiltT30Test, "MurimCore.HeroCamera.T_CORE_30_TiltedOnStairs",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraStairTiltT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		for (const double PitchDeg : {-3.0, -10.0, -20.0, -36.0})
		{
			FRig Rig(Dt);
			Rig.Input.Space.StairDescent = 1.0;
			Rig.Input.Space.StairTan = 17.9 / 26.0;
			Rig.Input.MouseDeltaYCounts = (-3.0 - PitchDeg) / 0.14;
			Rig.Run(4.0);
			const FMurimHeroCameraPose& Pose = Rig.Pose();
			const double Slope = Rig.Input.Space.StairTan;
			const double Nosing = 0.5 * 17.9 + (Rig.Input.FeetCm.X - Pose.LensCm.X) * Slope;
			const double Clear = (Pose.LensCm.Z - Nosing) / FMath::Sqrt(1.0 + Slope * Slope);
			TestTrue(AtStep(*FString::Printf(TEXT("%.0f degrees: %.0f cm away, %.1f from the nosings"), PitchDeg,
			                                 Pose.DistanceCm, Clear),
			                Dt),
			         Clear >= 18.0 && Pose.DistanceCm > (PitchDeg <= -20.0   ? 345.0
			                                             : PitchDeg <= -10.0 ? 220.0
			                                                                 : 175.0));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-30: A post brushes the lens while the view comes nearer by itself. Once that is over, the view goes out again
// without the wait and the ease that follow a wall.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraBrushT30Test, "MurimCore.HeroCamera.T_CORE_30_BrushIsNoWall",
                                 MurimHeroCameraTest::Flags)

bool FMurimHeroCameraBrushT30Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	for (const double Dt : CameraTimeSteps)
	{
		FRig Rig(Dt);
		Rig.SetGait(EMurimHeroGait::Sprint, 590.0);
		Rig.Run(3.0);
		Rig.Input.Space.StairDescent = 1.0;
		Rig.Input.Space.StairTan = 0.7;
		Rig.Run(0.3);
		Rig.ClearCm = Gap(Rig.Pose().FollowPointCm, Rig.Pose().LensCm) - 30.0;
		Rig.Step();
		TestTrue(AtStep(TEXT("The post is met"), Dt), Rig.Pose().bPulledIn);
		Rig.ClearCm = 1e6;
		Rig.Run(1.5);
		Rig.Input.Space.StairDescent = 0.0;
		double Behind = 0.0;
		for (int32 Left = FMath::RoundToInt32(1.0 / Dt); Left > 0; --Left)
		{
			const FMurimHeroCameraPose& Pose = Rig.Step();
			Behind = FMath::Max(Behind, Pose.WantedDistanceCm - Pose.DistanceCm);
		}
		TestTrue(AtStep(*FString::Printf(TEXT("Goes out with nothing in the way, %.1f cm behind"), Behind), Dt),
		         Behind < 0.1);
	}
	return !HasAnyErrors();
}

// T-CORE-31: The lens takes the same path at 1/30, 1/60 and 1/120 s, within 2 cm.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraTimeStepT31Test,
                                 "MurimCore.HeroCamera.T_CORE_31_SamePathAtAnyFrameRate", MurimHeroCameraTest::Flags)

namespace MurimHeroCameraTest
{
/** Feet at a time: a jog, a sprint through a curve, a stop, a jump, then a flight of steps down. */
FMurimVec3 PathAt(double T)
{
	const auto Travelled = [](double Time, double Start, double End, double Speed)
	{ return FMath::Clamp(Time - Start, 0.0, End - Start) * Speed; };
	const double Along = Travelled(T, 1.0, 3.0, 380.0) + Travelled(T, 3.0, 5.0, 590.0) + Travelled(T, 7.0, 9.0, 180.0);
	const double Bend = FMath::Clamp((T - 3.0) / 2.0, 0.0, 1.0);
	const double Air = FMath::Clamp((T - 6.0) / 0.6667, 0.0, 1.0);
	return FMurimVec3{Along, 200.0 * Bend * Bend * (3.0 - 2.0 * Bend),
	                  220.0 * Air * (1.0 - Air) - Travelled(T, 7.0, 9.0, 109.0)};
}

/** How far the mouse has gone by this time, in counts. Each frame gets its share, so every time step adds up the same.
 */
FMurimVec2 LookedBy(double T)
{
	return FMurimVec2{400.0 * FMath::Max(0.0, T - 2.0), 150.0 * FMath::Cos(T)};
}

/** The lens at every thirtieth of a second. */
TArray<FMurimVec3> LensPath(double Dt)
{
	FRig Rig(Dt);
	TArray<FMurimVec3> Path;
	const int32 Every = FMath::RoundToInt32(1.0 / (30.0 * Dt));
	const double Eps = 1e-6;
	for (int32 Frame = 1; Frame <= 10 * 30 * Every; ++Frame)
	{
		const double T = Frame * Dt;
		const double Began = T - Dt; // The gait holds for the frame, the rest is measured at its end
		Rig.Input.FeetCm = PathAt(T);
		Rig.Input.Motion.Gait = Began > 3.0 - Eps && Began < 5.0 - Eps ? EMurimHeroGait::Sprint : EMurimHeroGait::Jog;
		Rig.Input.Space.StairDescent = T > 7.0 - Eps && T < 9.0 - Eps ? 1.0 : 0.0;
		Rig.Input.Space.SideRoomCm = T > 2.0 - Eps && T < 2.5 - Eps ? 60.0 : 1000.0;
		Rig.Input.bSwapShoulder = FMath::Abs(T - 5.5) < 0.1 * Dt;
		const FMurimVec2 Looked = LookedBy(T);
		const FMurimVec2 LookedBefore = LookedBy(T - Dt);
		Rig.Input.MouseDeltaXCounts = Looked.X - LookedBefore.X;
		Rig.Input.MouseDeltaYCounts = Looked.Y - LookedBefore.Y;
		Rig.ClearCm = T > 4.0 - Eps && T < 4.3 - Eps ? 200.0 : 1e6;
		Rig.Step();
		if (Frame % Every == 0)
		{
			Path.Add(Rig.Pose().LensCm);
		}
	}
	return Path;
}
} // namespace MurimHeroCameraTest

bool FMurimHeroCameraTimeStepT31Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	const TArray<FMurimVec3> Fine = LensPath(1.0 / 120.0);
	for (const double Dt : {1.0 / 30.0, 1.0 / 60.0})
	{
		const TArray<FMurimVec3> Coarse = LensPath(Dt);
		TestEqual(TEXT("Same length"), Coarse.Num(), Fine.Num());
		double Worst = 0.0;
		int32 WorstAt = 0;
		for (int32 Index = 0; Index < FMath::Min(Fine.Num(), Coarse.Num()); ++Index)
		{
			const double Apart = Gap(Fine[Index], Coarse[Index]);
			WorstAt = Apart > Worst ? Index : WorstAt;
			Worst = FMath::Max(Worst, Apart);
		}
		TestTrue(
		    AtStep(*FString::Printf(TEXT("Within 2 cm of 1/120 s: %.3f cm, at %.2f s"), Worst, WorstAt / 30.0), Dt),
		    Worst <= 2.0);
	}
	return !HasAnyErrors();
}

// T-CORE-31: Full contract & edge coverage for all 11 FMurimHeroCameraModel public methods and uncovered branches.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCameraContractsT31Test,
                                 "MurimCore.HeroCamera.T_CORE_31_ContractsAndEdges", MurimHeroCameraTest::Flags)

bool FMurimHeroCameraContractsT31Test::RunTest(const FString& Parameters)
{
	using namespace MurimHeroCameraTest;
	const double Nan = std::numeric_limits<double>::quiet_NaN();
	const double Inf = std::numeric_limits<double>::infinity();

	// 1. Custom config ctor, GetConfig, Configure re-clamping existing Options, SetOptions clamps & NaN/Inf fallbacks
	FMurimHeroCameraConfig CustomCfg;
	CustomCfg.FovDeg = 80.0;
	CustomCfg.Explore.DistanceCm = 320.0;
	FMurimHeroCameraModel Cam(CustomCfg);
	TestEqual(TEXT("T-CORE-31 Ctor config FovDeg"), Cam.GetConfig().FovDeg, 80.0);
	TestEqual(TEXT("T-CORE-31 Ctor config Explore.DistanceCm"), Cam.GetConfig().Explore.DistanceCm, 320.0);

	FMurimHeroCameraOptions WideOpt;
	WideOpt.FovDeg = 90.0;
	WideOpt.DistanceScale = 1.20;
	WideOpt.Sensitivity = 2.0;
	Cam.SetOptions(WideOpt);
	TestEqual(TEXT("T-CORE-31 SetOptions stores FovDeg 90"), Cam.GetOptions().FovDeg, 90.0);

	FMurimHeroCameraConfig NarrowCfg;
	NarrowCfg.MinFovDeg = 70.0;
	NarrowCfg.MaxFovDeg = 80.0;
	NarrowCfg.MinDistanceScale = 0.90;
	NarrowCfg.MaxDistanceScale = 1.10;
	Cam.Configure(NarrowCfg);
	TestEqual(TEXT("T-CORE-31 Configure updates GetConfig MaxFovDeg"), Cam.GetConfig().MaxFovDeg, 80.0);
	TestEqual(TEXT("T-CORE-31 Configure re-clamps Options.FovDeg to 80"), Cam.GetOptions().FovDeg, 80.0);
	TestEqual(TEXT("T-CORE-31 Configure re-clamps Options.DistanceScale to 1.10"), Cam.GetOptions().DistanceScale, 1.10);
	TestEqual(TEXT("T-CORE-31 Configure updates Pose.FovDeg"), Cam.GetPose().FovDeg, 80.0);

	// Distinct boundary config (max-lag / max-sprint-distance) and inverted-range edge config via Configure and ctor
	FMurimHeroCameraConfig MaxLagCfg;
	MaxLagCfg.FollowLateralLagSec = 0.20;
	MaxLagCfg.Sprint.DistanceCm = 500.0;
	MaxLagCfg.FovDeg = 68.0;
	Cam.Configure(MaxLagCfg);
	TestEqual(TEXT("T-CORE-31 Boundary Configure updates GetConfig FollowLateralLagSec"),
	          Cam.GetConfig().FollowLateralLagSec, 0.20);
	TestEqual(TEXT("T-CORE-31 Boundary Configure updates GetConfig Sprint.DistanceCm"),
	          Cam.GetConfig().Sprint.DistanceCm, 500.0);
	TestEqual(TEXT("T-CORE-31 Boundary Configure updates GetConfig FovDeg"), Cam.GetConfig().FovDeg, 68.0);

	FMurimHeroCameraConfig InvertedRangeCfg;
	InvertedRangeCfg.MinFovDeg = 95.0;
	InvertedRangeCfg.MaxFovDeg = 60.0;
	FMurimHeroCameraModel InvertedCtorCam(InvertedRangeCfg);
	TestEqual(TEXT("T-CORE-31 Inverted-range ctor stores GetConfig MinFovDeg"), InvertedCtorCam.GetConfig().MinFovDeg,
	          95.0);
	TestEqual(TEXT("T-CORE-31 Inverted-range ctor stores GetConfig MaxFovDeg"), InvertedCtorCam.GetConfig().MaxFovDeg,
	          60.0);
	InvertedCtorCam.Configure(MaxLagCfg);
	InvertedCtorCam.Configure(InvertedRangeCfg);
	TestTrue(TEXT("T-CORE-31 Inverted-range Configure keeps finite clamped Options.FovDeg"),
	         FMath::IsFinite(InvertedCtorCam.GetOptions().FovDeg) &&
	             InvertedCtorCam.GetOptions().FovDeg == 95.0);

	// SetOptions lower/upper/NaN/Inf clamps
	FMurimHeroCameraModel OptCam;
	FMurimHeroCameraOptions LowOpt;
	LowOpt.FovDeg = 10.0;
	LowOpt.DistanceScale = 0.1;
	LowOpt.Sensitivity = -5.0;
	OptCam.SetOptions(LowOpt);
	TestEqual(TEXT("T-CORE-31 SetOptions lower clamp FovDeg"), OptCam.GetOptions().FovDeg, 65.0);
	TestEqual(TEXT("T-CORE-31 SetOptions lower clamp DistanceScale"), OptCam.GetOptions().DistanceScale, 0.85);
	TestEqual(TEXT("T-CORE-31 SetOptions lower clamp Sensitivity"), OptCam.GetOptions().Sensitivity, 0.01);

	FMurimHeroCameraOptions HighOpt;
	HighOpt.FovDeg = 200.0;
	HighOpt.DistanceScale = 5.0;
	HighOpt.Sensitivity = 99.0;
	OptCam.SetOptions(HighOpt);
	TestEqual(TEXT("T-CORE-31 SetOptions upper clamp FovDeg"), OptCam.GetOptions().FovDeg, 95.0);
	TestEqual(TEXT("T-CORE-31 SetOptions upper clamp DistanceScale"), OptCam.GetOptions().DistanceScale, 1.25);
	TestEqual(TEXT("T-CORE-31 SetOptions upper clamp Sensitivity"), OptCam.GetOptions().Sensitivity, 10.0);

	FMurimHeroCameraOptions NanOpt;
	NanOpt.FovDeg = Nan;
	NanOpt.DistanceScale = Nan;
	NanOpt.Sensitivity = Inf;
	OptCam.SetOptions(NanOpt);
	TestEqual(TEXT("T-CORE-31 SetOptions NaN FovDeg fallback"), OptCam.GetOptions().FovDeg, 75.0);
	TestEqual(TEXT("T-CORE-31 SetOptions NaN DistanceScale fallback"), OptCam.GetOptions().DistanceScale, 1.0);
	TestEqual(TEXT("T-CORE-31 SetOptions Inf Sensitivity fallback"), OptCam.GetOptions().Sensitivity, 1.0);

	// 2. Step !bPlaced lazy snap, Snap wrap/NaN/state clear
	{
		FMurimHeroCameraModel Lazy;
		FMurimHeroCameraInput LazyIn;
		LazyIn.FeetCm = FMurimVec3{500.0, -300.0, 100.0};
		const FMurimHeroCameraPose& P = Lazy.Step(1.0 / 60.0, LazyIn);
		CheckNear(*this, TEXT("T-CORE-31 Lazy snap X"), P.FollowPointCm.X, 500.0, Tiny);
		CheckNear(*this, TEXT("T-CORE-31 Lazy snap Y"), P.FollowPointCm.Y, -300.0, Tiny);
		CheckNear(*this, TEXT("T-CORE-31 Lazy snap Z"), P.FollowPointCm.Z, 240.0, Tiny);

		Lazy.Snap(FMurimVec3{0.0, 0.0, 0.0}, -90.0);
		CheckNear(*this, TEXT("T-CORE-31 Snap wraps negative yaw -90 -> 270"), Lazy.GetPose().YawDeg, 270.0, Tiny);
		Lazy.Snap(FMurimVec3{0.0, 0.0, 0.0}, 450.0);
		CheckNear(*this, TEXT("T-CORE-31 Snap wraps overflow yaw 450 -> 90"), Lazy.GetPose().YawDeg, 90.0, Tiny);
		Lazy.Snap(FMurimVec3{0.0, 0.0, 0.0}, Nan);
		CheckNear(*this, TEXT("T-CORE-31 Snap NaN yaw -> 0"), Lazy.GetPose().YawDeg, 0.0, Tiny);
	}

	// 3. Step dt<=0, NaN, >0.25 clamp, NaN mouse/Space inputs, SideRoom < ProbeRadius
	{
		FMurimHeroCameraModel DtA;
		FMurimHeroCameraModel DtB;
		FMurimHeroCameraInput In;
		DtA.Snap(In.FeetCm, 0.0);
		DtB.Snap(In.FeetCm, 0.0);
		DtA.Step(1.0 / 60.0, In);
		DtB.Step(1.0 / 60.0, In);
		In.Motion.Gait = EMurimHeroGait::Sprint;
		In.Motion.Phase = EMurimHeroPhase::Steady;
		// dt <= 0 and NaN do not advance distance and stay finite
		const double DistBefore = DtA.GetPose().DistanceCm;
		DtA.Step(0.0, In);
		DtA.Step(-0.1, In);
		DtA.Step(Nan, In);
		TestEqual(TEXT("T-CORE-31 dt<=0/NaN leaves DistanceCm unchanged"), DtA.GetPose().DistanceCm, DistBefore);
		// dt > 0.25 clamps identically to 0.25
		DtA.Step(1.0, In);
		DtB.Step(0.25, In);
		CheckNear(*this, TEXT("T-CORE-31 dt>0.25 clamps to 0.25"), DtA.GetPose().DistanceCm, DtB.GetPose().DistanceCm,
		          Tiny);

		// NaN mouse/SideRoom/ClutterNudge stay finite
		FMurimHeroCameraInput NanIn;
		NanIn.MouseDeltaXCounts = Nan;
		NanIn.MouseDeltaYCounts = Nan;
		NanIn.Space.SideRoomCm = Nan;
		NanIn.Space.ClutterNudgeCm = Nan;
		const FMurimHeroCameraPose& NanPose = DtA.Step(1.0 / 60.0, NanIn);
		TestTrue(TEXT("T-CORE-31 NaN inputs produce finite pose"),
		         FMath::IsFinite(NanPose.YawDeg) && FMath::IsFinite(NanPose.PitchDeg) &&
		             FMath::IsFinite(NanPose.SideOffsetCm) && FMath::IsFinite(NanPose.NudgeCm));

		// SideRoomCm < ProbeRadiusCm (10 < 18) clamps FittingOffset to 0
		FMurimHeroCameraModel Tight;
		FMurimHeroCameraInput TightIn;
		Tight.Snap(TightIn.FeetCm, 0.0);
		TightIn.Space.SideRoomCm = 10.0;
		Tight.Step(1.0 / 60.0, TightIn);
		CheckNear(*this, TEXT("T-CORE-31 SideRoom < ProbeRadius clamps SideOffset to 0"), Tight.GetPose().SideOffsetCm,
		          0.0, Tiny);
	}

	// 4. StepRecenter: bFacingViewer (>120 deg) suppression + MouseDeltaYCounts!=0 wait reset
	{
		FMurimHeroCameraModel Rec;
		FMurimHeroCameraOptions RecOpt;
		RecOpt.bRecenter = true;
		Rec.SetOptions(RecOpt);
		FMurimHeroCameraInput RecIn;
		RecIn.Motion.FacingYawDeg = 180.0; // 180 deg > FacingViewerDeg (120)
		RecIn.Motion.SpeedCmPerSec = 380.0;
		Rec.Snap(RecIn.FeetCm, 0.0);
		for (int32 i = 0; i < 200; ++i)
		{
			Rec.Step(1.0 / 60.0, RecIn);
			Rec.CommitResolved(1e6, -1.0);
		}
		TestFalse(TEXT("T-CORE-31 bFacingViewer suppresses recenter"), Rec.GetPose().bAutoTurning);
		CheckNear(*this, TEXT("T-CORE-31 bFacingViewer keeps Yaw == 0"), Rec.GetPose().YawDeg, 0.0, Tiny);
		// Stopping (Speed <= 1) lifts bFacingViewer suppression
		RecIn.Motion.SpeedCmPerSec = 0.0;
		for (int32 i = 0; i < 20; ++i)
		{
			Rec.Step(1.0 / 60.0, RecIn);
			Rec.CommitResolved(1e6, -1.0);
		}
		TestTrue(TEXT("T-CORE-31 Standing hero allows recenter"), Rec.GetPose().bAutoTurning);

		// MouseDeltaYCounts != 0 resets SinceLookSec wait timer
		Rec.Snap(RecIn.FeetCm, 0.0);
		RecIn.Motion.FacingYawDeg = 90.0;
		RecIn.Motion.SpeedCmPerSec = 380.0;
		for (int32 i = 0; i < 60; ++i) // 1.0 s
		{
			Rec.Step(1.0 / 60.0, RecIn);
			Rec.CommitResolved(1e6, -1.0);
		}
		RecIn.MouseDeltaYCounts = 1.0;
		Rec.Step(1.0 / 60.0, RecIn);
		Rec.CommitResolved(1e6, -1.0);
		RecIn.MouseDeltaYCounts = 0.0;
		for (int32 i = 0; i < 60; ++i) // +1.0 s (only 1.0 s since Y look < 1.5 s)
		{
			Rec.Step(1.0 / 60.0, RecIn);
			Rec.CommitResolved(1e6, -1.0);
		}
		TestFalse(TEXT("T-CORE-31 MouseDeltaYCounts reset recenter wait"), Rec.GetPose().bAutoTurning);
		for (int32 i = 0; i < 45; ++i) // +0.75 s (1.75 s > 1.5 s)
		{
			Rec.Step(1.0 / 60.0, RecIn);
			Rec.CommitResolved(1e6, -1.0);
		}
		TestTrue(TEXT("T-CORE-31 Recenter starts after wait post MouseDeltaY"), Rec.GetPose().bAutoTurning);
	}

	// 5. MaxTrailCm, MaxVerticalLagCm, and MatchVelocity Steady > Speed rescale
	{
		FMurimHeroCameraModel Lag;
		FMurimHeroCameraInput LagIn;
		LagIn.Motion.bGrounded = false;
		Lag.Snap(LagIn.FeetCm, 0.0);
		Lag.Step(1.0 / 60.0, LagIn);
		LagIn.FeetCm = FMurimVec3{500.0, 0.0, 500.0};
		const FMurimHeroCameraPose& P = Lag.Step(1.0 / 60.0, LagIn);
		const double LateralLag = FMath::Abs(P.FollowPointCm.X - 500.0);
		const double VertLag = FMath::Abs((P.FollowPointCm.Z - 140.0) - 500.0);
		CheckNear(*this, TEXT("T-CORE-31 MaxTrailCm caps lateral lag at 100 cm"), LateralLag, 100.0, 1e-3);
		CheckNear(*this, TEXT("T-CORE-31 MaxVerticalLagCm caps vertical lag at 60 cm"), VertLag, 60.0, 1e-3);

		// MatchVelocity Steady > Speed rescale: cruise at 590 cm/s then stop dead on 1 frame
		FMurimHeroCameraModel Vel;
		FMurimHeroCameraInput VelIn;
		Vel.Snap(VelIn.FeetCm, 0.0);
		for (int32 i = 0; i < 30; ++i)
		{
			VelIn.FeetCm.X += 590.0 / 60.0;
			Vel.Step(1.0 / 60.0, VelIn);
		}
		const FMurimHeroCameraPose& StoppedPose = Vel.Step(1.0 / 60.0, VelIn);
		TestTrue(TEXT("T-CORE-31 Sudden stop rescales SteadyVel cleanly"), FMath::IsFinite(StoppedPose.FollowPointCm.X));
	}

	// 6. CommitResolved edges, AsksUsualView lifecycle, SuddenlyClearCm re-wait, OpacityAt vertical clamps, LimitNudge clamps
	{
		FRig Rig(1.0 / 60.0);
		Rig.Run(0.5);
		TestFalse(TEXT("T-CORE-31 AsksUsualView false in open"), Rig.Model.AsksUsualView());

		// Proposal vs CommitResolved diff
		Rig.Model.Step(1.0 / 60.0, Rig.Input);
		TestFalse(TEXT("T-CORE-31 Step proposal bPulledIn is false"), Rig.Model.GetPose().bPulledIn);
		const FMurimHeroCameraPose& Pulled = Rig.Model.CommitResolved(90.0, 90.0);
		TestTrue(TEXT("T-CORE-31 CommitResolved sets bPulledIn true"), Pulled.bPulledIn);

		// Close view raises AsksUsualView true, clearing naturally or via Snap returns it to false
		Rig.ClearCm = 90.0;
		Rig.Run(0.5);
		TestTrue(TEXT("T-CORE-31 AsksUsualView true when close-up raised"), Rig.Model.AsksUsualView());
		Rig.ClearCm = 1.0e6;
		Rig.Run(4.0);
		TestFalse(TEXT("T-CORE-31 AsksUsualView clears after wall opens back up"), Rig.Model.AsksUsualView());
		Rig.ClearCm = 90.0;
		Rig.Run(0.5);
		TestTrue(TEXT("T-CORE-31 AsksUsualView re-engages on second close-up"), Rig.Model.AsksUsualView());
		// Snap clears closeness/bHeld/nudge while keeping options
		Rig.Model.Snap(Rig.Input.FeetCm, 0.0);
		TestFalse(TEXT("T-CORE-31 Snap clears AsksUsualView"), Rig.Model.AsksUsualView());
		TestFalse(TEXT("T-CORE-31 Snap clears bPulledIn"), Rig.Model.GetPose().bPulledIn);

		// Negative and NaN ClearDistanceCm clamp to 0 -> HeroOpacity == 0.0; NaN UsualClearCm safe
		Rig.Model.Step(1.0 / 60.0, Rig.Input);
		const FMurimHeroCameraPose& NegClear = Rig.Model.CommitResolved(-50.0, Nan);
		TestEqual(TEXT("T-CORE-31 Clear<0 clamps to 0 with HeroOpacity==0"), NegClear.HeroOpacity, 0.0);
		Rig.Model.Step(1.0 / 60.0, Rig.Input);
		const FMurimHeroCameraPose& NanClear = Rig.Model.CommitResolved(Nan, Nan);
		TestEqual(TEXT("T-CORE-31 Clear=NaN clamps to 0 with HeroOpacity==0"), NanClear.HeroOpacity, 0.0);

		// SuddenlyClearCm re-wait branch: pull to 100, ease to 120 past ReturnSec (0.70 s), then clear to 1e6 -> must re-wait 0.20 s
		FRig ReWait(1.0 / 60.0);
		ReWait.Run(0.5);
		ReWait.ClearCm = 100.0;
		ReWait.Step();
		ReWait.ClearCm = 120.0;
		ReWait.Run(0.70);
		CheckNear(*this, TEXT("T-CORE-31 Reached 120 cm intermediate wall"),
		          Gap(ReWait.Pose().WallLensCm, ReWait.Pose().FollowPointCm), 120.0, 0.5);
		TestTrue(TEXT("T-CORE-31 Still held at 120 cm"), ReWait.Pose().bPulledIn);
		ReWait.ClearCm = 1e6;
		ReWait.Run(0.15); // inside 0.20 s re-wait
		CheckNear(*this, TEXT("T-CORE-31 SuddenlyClearCm triggers fresh wait at 120 cm"),
		          Gap(ReWait.Pose().WallLensCm, ReWait.Pose().FollowPointCm), 120.0, 0.5);
		ReWait.Run(0.80);
		TestFalse(TEXT("T-CORE-31 Returns to open after re-wait"), ReWait.Pose().bPulledIn);

		// OpacityAt vertical clamps: Height < 0 (looking steep up, LensCm.Z < 0) and Height > 168 (looking steep down)
		FMurimHeroCameraModel OpCam;
		FMurimHeroCameraInput OpIn;
		OpCam.Snap(OpIn.FeetCm, 0.0);
		OpIn.MouseDeltaYCounts = -400.0; // +50 deg up -> at 300 cm reach, LensCm.Z ~ -90 cm (Height < 0)
		OpCam.Step(1.0 / 60.0, OpIn);
		const FMurimHeroCameraPose& BelowFar = OpCam.CommitResolved(300.0, -1.0);
		TestTrue(TEXT("T-CORE-31 OpacityAt Height<0 lens below feet"), BelowFar.LensCm.Z < 0.0);
		TestEqual(TEXT("T-CORE-31 OpacityAt Height<0 far == 1"), BelowFar.HeroOpacity, 1.0);

		OpCam.Snap(OpIn.FeetCm, 0.0);
		OpIn.MouseDeltaYCounts = 900.0; // -70 deg down -> at 50 cm reach, LensCm.Z ~ 187 cm (Height > 168)
		OpCam.Step(1.0 / 60.0, OpIn);
		const FMurimHeroCameraPose& AboveClose = OpCam.CommitResolved(50.0, -1.0);
		TestTrue(TEXT("T-CORE-31 OpacityAt Height>168 lens above head"), AboveClose.LensCm.Z > 168.0);
		TestEqual(TEXT("T-CORE-31 OpacityAt Height>168 close == 0"), AboveClose.HeroOpacity, 0.0);

		OpCam.Snap(OpIn.FeetCm, 0.0);
		OpIn.MouseDeltaYCounts = 900.0; // -70 deg down -> at 250 cm reach, LensCm.Z > 168 and Gap > 100
		OpCam.Step(1.0 / 60.0, OpIn);
		const FMurimHeroCameraPose& AboveFar = OpCam.CommitResolved(250.0, -1.0);
		TestEqual(TEXT("T-CORE-31 OpacityAt Height>168 far == 1"), AboveFar.HeroOpacity, 1.0);

		// LimitNudge outward clamp (NudgeNowCm > Outward) & inward clamp (-Inward)
		FRig OutNudge(1.0 / 60.0);
		OutNudge.Run(0.5);
		OutNudge.Input.Space.ClutterNudgeCm = 40.0;
		OutNudge.Run(0.8);
		CheckNear(*this, TEXT("T-CORE-31 Outward nudge built to +40"), OutNudge.Pose().NudgeCm, 40.0, 0.5);
		const double ReachNow = Gap(OutNudge.Pose().FollowPointCm, OutNudge.Pose().WallLensCm);
		OutNudge.ClearCm = ReachNow + 10.0; // only 10 cm outward room past wall lens
		OutNudge.Step();
		CheckNear(*this, TEXT("T-CORE-31 LimitNudge clamps outward NudgeCm to 10"), OutNudge.Pose().NudgeCm, 10.0, 0.5);

		FRig InNudge(1.0 / 60.0);
		InNudge.Run(0.5);
		InNudge.Input.Space.ClutterNudgeCm = -40.0;
		InNudge.Run(0.8);
		CheckNear(*this, TEXT("T-CORE-31 Inward nudge built to -40"), InNudge.Pose().NudgeCm, -40.0, 0.5);
		InNudge.ClearCm = 160.0; // near CloseDistanceCm=150 -> Inward <= ~10 cm
		InNudge.Step();
		TestTrue(TEXT("T-CORE-31 LimitNudge clamps inward NudgeCm near CloseDistanceCm"),
		         InNudge.Pose().NudgeCm >= -15.0 && InNudge.Pose().NudgeCm <= 0.0);
	}

	// 7. StairDistance direct contract: default, NaN fallback, flat Closing<0.05 -> 600, steep -> 150, StairLiftCm > 0
	{
		FMurimHeroCameraModel StairCam;
		StairCam.Snap(FMurimVec3{0.0, 0.0, 0.0}, 0.0);
		FMurimHeroCameraSpace DefSpace;
		const double DefDist = StairCam.StairDistance(DefSpace);
		TestTrue(TEXT("T-CORE-31 StairDistance default in (180, 260)"), DefDist > 180.0 && DefDist < 260.0);

		FMurimHeroCameraSpace NanSpace;
		NanSpace.StairTan = Nan;
		NanSpace.StairLiftCm = Nan;
		CheckNear(*this, TEXT("T-CORE-31 StairDistance NaN matches default"), StairCam.StairDistance(NanSpace), DefDist,
		          Tiny);

		FMurimHeroCameraSpace FlatSpace;
		FlatSpace.StairTan = 0.0; // Closing < 0.05 -> clamped to 0.05 -> clamped to MaxDistanceCm (600)
		TestEqual(TEXT("T-CORE-31 StairDistance flat Closing<0.05 clamps to 600"), StairCam.StairDistance(FlatSpace),
		          600.0);

		FMurimHeroCameraSpace SteepSpace;
		SteepSpace.StairTan = 2.0; // clamps to LeastStairCm (150)
		TestEqual(TEXT("T-CORE-31 StairDistance steep clamps to 150"), StairCam.StairDistance(SteepSpace), 150.0);

		FMurimHeroCameraSpace LiftedSpace;
		LiftedSpace.StairTan = 0.60;
		LiftedSpace.StairLiftCm = 20.0;
		const double LiftedDist = StairCam.StairDistance(LiftedSpace);
		TestTrue(TEXT("T-CORE-31 StairDistance shrinks with positive StairLiftCm"),
		         LiftedDist >= 150.0 && LiftedDist < DefDist - 20.0);
	}

	return !HasAnyErrors();
}

#endif

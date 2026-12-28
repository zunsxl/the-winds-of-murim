#include "Misc/AutomationTest.h"
#include "MurimCoreMath.h"
#include "MurimHeroLocomotionModel.h"

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

namespace
{
constexpr EAutomationTestFlags GMurimHeroMoveTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr double TimeSteps[] = {1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0};

double Size2D(const FMurimVec2& V)
{
	return FMath::Sqrt(V.X * V.X + V.Y * V.Y);
}

FMurimHeroIntent Toward(double YawDeg, bool bSprint = false, bool bWalk = false)
{
	FMurimHeroIntent Intent;
	Intent.MoveDir = FMurimVec2{MurimCoreMath::LutCosDeg(YawDeg), MurimCoreMath::LutSinDeg(YawDeg)};
	Intent.bSprint = bSprint;
	Intent.bWalk = bWalk;
	return Intent;
}

FMurimHeroIntent GaitIntent(EMurimHeroGait Gait, double YawDeg = 0.0)
{
	return Toward(YawDeg, Gait == EMurimHeroGait::Sprint, Gait == EMurimHeroGait::Walk);
}

/** A hero on an endless flat floor that never gets in the way. */
struct FFlatRun
{
	explicit FFlatRun(double InDt) : Dt(InDt)
	{
		Model.Reset(0.0);
	}

	void Step(const FMurimHeroIntent& Intent)
	{
		const double SpeedUp = Model.GetMotion().VerticalCmPerSec;
		Model.Step(Dt, Intent, Ground);
		const FMurimHeroMotion& Motion = Model.GetMotion();
		const FMurimVec2 Mean = Model.GetStepVelocity();
		Pos.X += Mean.X * Dt;
		Pos.Y += Mean.Y * Dt;
		TravelCm += Size2D(Mean) * Dt;
		double Vertical = Motion.VerticalCmPerSec;
		if (!Motion.bGrounded)
		{
			const double From = Motion.bJumpStarted ? Model.GetJumpSpeedCmPerSec() : SpeedUp;
			Height += 0.5 * (From + Vertical) * Dt;
			Top = FMath::Max(Top, Height);
			Ground.bGrounded = Vertical <= 0.0 && Height <= FloorZ;
			Height = Ground.bGrounded ? FloorZ : Height;
		}
		const double Before = Motion.Stride01;
		Model.CommitResolved(Mean, Vertical, Dt);
		if (bTellLanding && Ground.bGrounded)
		{
			Model.CommitLanding();
		}
		const double Gained = Model.GetMotion().Stride01 - Before;
		Strides += Gained < -0.5 ? Gained + 1.0 : (Gained > 0.5 ? Gained - 1.0 : Gained);
		Time += Dt;
	}

	void Run(const FMurimHeroIntent& Intent, double Seconds)
	{
		for (int32 Left = FMath::RoundToInt32(Seconds / Dt); Left > 0; --Left)
		{
			Step(Intent);
		}
	}

	/** Seconds until the condition holds, or a large number. */
	template <typename TCondition>
	double TimeUntil(const FMurimHeroIntent& Intent, TCondition Condition, double LimitSec = 3.0)
	{
		const double Start = Time;
		while (Time - Start < LimitSec)
		{
			Step(Intent);
			if (Condition(Model.GetMotion()))
			{
				return Time - Start;
			}
		}
		return 1.0e6;
	}

	FMurimHeroLocomotionModel Model;
	FMurimHeroGround Ground;
	FMurimVec2 Pos;
	double Dt;
	double Time = 0.0;
	double TravelCm = 0.0;
	double Strides = 0.0;
	double Height = 0.0;
	double Top = 0.0;
	double FloorZ = 0.0;
	bool bTellLanding = false;
};

FString At(const TCHAR* What, double Dt)
{
	return FString::Printf(TEXT("%s at 1/%d s"), What, FMath::RoundToInt32(1.0 / Dt));
}

bool Near(double Value, double Wanted, double Tolerance)
{
	return FMath::Abs(Value - Wanted) <= Tolerance;
}

double AngleApart(double A, double B)
{
	return FMath::Abs(MurimCoreMath::ShortestAngleDeltaDeg(A, B));
}
} // namespace

// T-CORE-21: Each gait holds its set speed within 3% and its step rate within 5% at 1/30, 1/60 and 1/120 s.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSpeedTest, "Murim.Core.Hero.T_CORE_21_SpeedAndRhythm",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroSpeedTest::RunTest(const FString& Parameters)
{
	const FMurimHeroMovementConfig C;
	const struct
	{
		EMurimHeroGait Gait;
		double Speed;
		double StepsPerSec;
	} Rows[] = {{EMurimHeroGait::Walk, C.WalkSpeedCmPerSec, C.WalkStepsPerSec},
	            {EMurimHeroGait::Jog, C.JogSpeedCmPerSec, C.JogStepsPerSec},
	            {EMurimHeroGait::Sprint, C.SprintSpeedCmPerSec, C.SprintStepsPerSec}};
	for (const double Dt : TimeSteps)
	{
		for (const auto& Row : Rows)
		{
			FFlatRun Run(Dt);
			Run.Run(GaitIntent(Row.Gait, 35.0), 1.0);
			const double FromCm = Run.TravelCm;
			const double FromStrides = Run.Strides;
			Run.Run(GaitIntent(Row.Gait, 35.0), 10.0);
			const double Speed = (Run.TravelCm - FromCm) / 10.0;
			const double Steps = 2.0 * (Run.Strides - FromStrides) / 10.0;
			TestTrue(At(*FString::Printf(TEXT("T-CORE-21 speed %.2f of %.2f"), Speed, Row.Speed), Dt),
			         Near(Speed, Row.Speed, 0.03 * Row.Speed));
			TestTrue(At(*FString::Printf(TEXT("T-CORE-21 %.3f of %.3f steps/s"), Steps, Row.StepsPerSec), Dt),
			         Near(Steps, Row.StepsPerSec, 0.05 * Row.StepsPerSec));
			const FMurimHeroMotion& M = Run.Model.GetMotion();
			TestEqual(TEXT("T-CORE-21 gait"), static_cast<int32>(M.Gait), static_cast<int32>(Row.Gait));
			TestEqual(TEXT("T-CORE-21 steady"), static_cast<int32>(M.Phase),
			          static_cast<int32>(EMurimHeroPhase::Steady));
			TestTrue(TEXT("T-CORE-21 reported rate"), Near(M.StepsPerSec, Row.StepsPerSec, 0.05 * Row.StepsPerSec));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-21: A gait change eases over 0.3 s with no jump in speed, and sprinting never tires.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroGaitChangeTest, "Murim.Core.Hero.T_CORE_21_GaitChangeEases",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroGaitChangeTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		FFlatRun Run(Dt);
		Run.Run(GaitIntent(EMurimHeroGait::Jog), 1.0);
		const EMurimHeroGait Order[] = {EMurimHeroGait::Sprint, EMurimHeroGait::Walk, EMurimHeroGait::Jog};
		for (const EMurimHeroGait Gait : Order)
		{
			const double From = Run.Model.GetMotion().SpeedCmPerSec;
			const double To = Run.Model.GetSetSpeedCmPerSec(Gait);
			double Last = From;
			double Sharpest = 0.0;
			const double Taken = Run.TimeUntil(GaitIntent(Gait),
			                                   [&](const FMurimHeroMotion& M)
			                                   {
				                                   Sharpest =
				                                       FMath::Max(Sharpest, FMath::Abs(M.SpeedCmPerSec - Last) / Dt);
				                                   Last = M.SpeedCmPerSec;
				                                   return Near(M.SpeedCmPerSec, To, 1.0);
			                                   });
			TestTrue(At(*FString::Printf(TEXT("T-CORE-21 change in %.3f s"), Taken), Dt), Taken >= 0.2 && Taken <= 0.4);
			TestTrue(At(TEXT("T-CORE-21 never all at once"), Dt), Sharpest <= 1.55 * FMath::Abs(To - From) / 0.3);
			Run.Run(GaitIntent(Gait), 0.5);
		}
		Run.Run(GaitIntent(EMurimHeroGait::Sprint), 120.0);
		TestTrue(TEXT("T-CORE-21 sprint has no cost"), Near(Run.Model.GetMotion().SpeedCmPerSec, 590.0, 1.0));
	}
	return !HasAnyErrors();
}

// T-CORE-21: Turning while changing gait must not brake or accelerate a second time on top of the ease.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCornerGaitTest, "Murim.Core.Hero.T_CORE_21_GaitChangeInATurn",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroCornerGaitTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (const EMurimHeroGait Fast : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const double Turn : {-180.0, -90.0, 45.0, 90.0, 180.0})
			{
				FFlatRun Run(Dt);
				Run.Run(GaitIntent(Fast), 1.0);
				const FMurimHeroIntent Walk = GaitIntent(EMurimHeroGait::Walk, Turn);
				const double Start = Run.Model.GetMotion().SpeedCmPerSec;
				const double End = Run.Model.GetSetSpeedCmPerSec(EMurimHeroGait::Walk);
				const double Duration = Run.Model.GetConfig().GaitChangeSec;
				const FString Case = At(*FString::Printf(TEXT("T-CORE-21 from %.0f turning %.0f"), Start, Turn), Dt);
				double Last = Start;
				double Peak = 0.0;
				for (int32 Step = 0; Step < FMath::RoundToInt32(Duration / Dt); ++Step)
				{
					Run.Step(Walk);
					const FMurimHeroMotion& Motion = Run.Model.GetMotion();
					if (Step == 0)
					{
						TestTrue(Case + TEXT(": turns at once"), AngleApart(Motion.FacingYawDeg, 0.0) > 0.0);
					}
					Peak = FMath::Max(Peak, FMath::Abs(Last - Motion.SpeedCmPerSec) / Dt);
					Last = Motion.SpeedCmPerSec;
				}
				TestTrue(Case + TEXT(": reaches walk speed on time"), Near(Last, End, 1.0));
				TestTrue(Case + TEXT(": eases into the walk"), Peak <= 1.55 * (Start - End) / Duration);
			}
			FFlatRun Leaving(Dt);
			Leaving.Run(GaitIntent(EMurimHeroGait::Walk), 1.0);
			Leaving.Run(GaitIntent(EMurimHeroGait::Walk, 180.0), 0.2);
			const double From = Leaving.Model.GetMotion().SpeedCmPerSec;
			const double To = Leaving.Model.GetSetSpeedCmPerSec(Fast);
			const double Duration = Leaving.Model.GetConfig().GaitChangeSec;
			const double Before = Leaving.TravelCm;
			TestTrue(At(TEXT("T-CORE-21 already slowed for the turn"), Dt),
			         From < 0.9 * Leaving.Model.GetConfig().WalkSpeedCmPerSec);
			Leaving.Run(GaitIntent(Fast, Leaving.Model.GetMotion().FacingYawDeg), Duration);
			TestTrue(At(TEXT("T-CORE-21 eases out of the corner from the reduced speed"), Dt),
			         Near(Leaving.TravelCm - Before, 0.5 * (From + To) * Duration, 0.1));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-22: Start, stop and reverse times are within 50 ms for every gait, over the distances in the baseline.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStartStopTest, "Murim.Core.Hero.T_CORE_22_StartStopReverse",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroStartStopTest::RunTest(const FString& Parameters)
{
	const FMurimHeroMovementConfig C;
	const double JogReverse = C.JogStopSec + C.JogStartSec + C.SprintReverseSec - C.SprintStopSec - C.SprintStartSec;
	const struct
	{
		EMurimHeroGait Gait;
		double StartSec, StopSec, ReverseSec, StartCm, StopCm;
	} Rows[] = {{EMurimHeroGait::Walk, C.WalkStartSec, C.WalkStopSec, 0.0, 14.0, 12.6},
	            {EMurimHeroGait::Jog, C.JogStartSec, C.JogStopSec, JogReverse, 47.5, 38.0},
	            {EMurimHeroGait::Sprint, C.SprintStartSec, C.SprintStopSec, C.SprintReverseSec, 110.0, 75.0}};
	for (const double Dt : TimeSteps)
	{
		for (const auto& Row : Rows)
		{
			FFlatRun Run(Dt);
			const FMurimHeroIntent Go = GaitIntent(Row.Gait);
			const double Set = Run.Model.GetSetSpeedCmPerSec(Row.Gait);
			const double Start =
			    Run.TimeUntil(Go, [&](const FMurimHeroMotion& M) { return M.SpeedCmPerSec > Set - 0.5; });
			TestTrue(At(*FString::Printf(TEXT("T-CORE-22 start %.3f of %.3f s"), Start, Row.StartSec), Dt),
			         Near(Start, Row.StartSec, 0.05));
			const double StartCm = Run.Pos.X - Set * (Start - Row.StartSec);
			TestTrue(At(*FString::Printf(TEXT("T-CORE-22 start %.1f of %.1f cm"), StartCm, Row.StartCm), Dt),
			         Near(StartCm, Row.StartCm, 0.05 * Row.StartCm));

			Run.Run(Go, 1.0);
			const double StopFrom = Run.Pos.X;
			const double Stop =
			    Run.TimeUntil(FMurimHeroIntent{}, [](const FMurimHeroMotion& M) { return M.SpeedCmPerSec < 0.5; });
			TestTrue(At(*FString::Printf(TEXT("T-CORE-22 stop %.3f of %.3f s"), Stop, Row.StopSec), Dt),
			         Near(Stop, Row.StopSec, 0.05));
			TestTrue(At(*FString::Printf(TEXT("T-CORE-22 stop %.1f of %.1f cm"), Run.Pos.X - StopFrom, Row.StopCm), Dt),
			         Near(Run.Pos.X - StopFrom, Row.StopCm, 0.05 * Row.StopCm));
			const double Rested = Run.Pos.X;
			Run.Run(FMurimHeroIntent{}, 0.5);
			TestEqual(TEXT("T-CORE-22 stays put"), Run.Pos.X, Rested);
			TestEqual(TEXT("T-CORE-22 idle"), static_cast<int32>(Run.Model.GetMotion().Phase),
			          static_cast<int32>(EMurimHeroPhase::Idle));
			if (Row.Gait == EMurimHeroGait::Walk)
			{
				FFlatRun Corner(Dt);
				Corner.Run(Go, 1.0);
				Corner.Run(GaitIntent(Row.Gait, 180.0), 0.2);
				const double Entry = Corner.Model.GetMotion().SpeedCmPerSec;
				const double BrakeSec = C.WalkStopSec * Entry / Set;
				const double Before = Corner.TravelCm;
				Corner.Run(FMurimHeroIntent{}, C.WalkStopSec + Dt);
				TestTrue(At(TEXT("T-CORE-22 brakes from the speed in the corner"), Dt),
				         Near(Corner.TravelCm - Before, 0.5 * Entry * BrakeSec, 0.1));
			}
			if (Row.ReverseSec > 0.0)
			{
				FFlatRun Back(Dt);
				Back.Run(Go, 1.0);
				bool bPivoted = false;
				const double Reverse = Back.TimeUntil(GaitIntent(Row.Gait, 180.0),
				                                      [&](const FMurimHeroMotion& M)
				                                      {
					                                      bPivoted |= M.Phase == EMurimHeroPhase::Pivot;
					                                      return M.VelocityCmPerSec.X < -(Set - 0.5);
				                                      });
				TestTrue(At(*FString::Printf(TEXT("T-CORE-22 reverse %.3f of %.3f s"), Reverse, Row.ReverseSec), Dt),
				         Near(Reverse, Row.ReverseSec, 0.05));
				TestTrue(At(TEXT("T-CORE-22 plants and pivots"), Dt), bPivoted);
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-23: The legs carry the velocity round. Only a planted pivot turns the hips against it, and then slowly.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroTurnTest, "Murim.Core.Hero.T_CORE_23_TurnsWithoutGliding",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroTurnTest::RunTest(const FString& Parameters)
{
	const EMurimHeroGait Gaits[] = {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint};
	for (const double Dt : TimeSteps)
	{
		for (const EMurimHeroGait Gait : Gaits)
		{
			for (double Turn = -180.0; Turn <= 180.0; Turn += 15.0)
			{
				for (const double Before : {0.0, 0.1, 1.0})
				{
					FFlatRun Run(Dt);
					Run.Run(GaitIntent(Gait), Before);
					const double Set = Run.Model.GetSetSpeedCmPerSec(Gait);
					double WorstApart = 0.0;
					double WorstGlide = 0.0;
					double Lead = 0.0;
					for (double Time = 0.0; Time < 1.2; Time += Dt)
					{
						Run.Step(GaitIntent(Gait, Turn));
						const FMurimHeroMotion& M = Run.Model.GetMotion();
						const double Apart =
						    M.SpeedCmPerSec > 1.0
						        ? AngleApart(M.FacingYawDeg,
						                     MurimCoreMath::Atan2Deg(M.VelocityCmPerSec.Y, M.VelocityCmPerSec.X))
						        : 0.0;
						(M.Phase == EMurimHeroPhase::Pivot ? WorstGlide : WorstApart) =
						    FMath::Max(M.Phase == EMurimHeroPhase::Pivot ? WorstGlide : WorstApart,
						               M.Phase == EMurimHeroPhase::Pivot
						                   ? M.SpeedCmPerSec * FMath::Abs(MurimCoreMath::LutSinDeg(Apart))
						                   : Apart);
						Lead = FMath::Max(Lead, AngleApart(M.TorsoYawDeg, M.FacingYawDeg));
					}
					const FString Case = FString::Printf(TEXT("T-CORE-23 gait %d, %.0f deg after %.1f s at 1/%.0f"),
					                                     static_cast<int32>(Gait), Turn, Before, 1.0 / Dt);
					TestTrue(Case + FString::Printf(TEXT(": legs %.2f deg off the way"), WorstApart),
					         WorstApart <= 1.0);
					TestTrue(Case + FString::Printf(TEXT(": %.0f cm/s sideways in a pivot"), WorstGlide),
					         WorstGlide <= 0.35 * Set);
					TestTrue(Case + TEXT(": torso leads, within its limit"),
					         Lead <= 35.01 && (FMath::Abs(Turn) < 45.0 || Lead >= 10.0));
					const FMurimHeroMotion& End = Run.Model.GetMotion();
					TestTrue(Case + TEXT(": arrives"), AngleApart(End.FacingYawDeg, Turn) < 0.5 &&
					                                       AngleApart(End.TorsoYawDeg, Turn) < 0.5 &&
					                                       Near(End.SpeedCmPerSec, Set, 1.0));
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-23: The torso moves on the first step after the key, before the legs have turned.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroTorsoTest, "Murim.Core.Hero.T_CORE_23_TorsoLeads", GMurimHeroMoveTestFlags)
bool FMurimHeroTorsoTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (const double Turn : {-170.0, -80.0, 80.0, 170.0})
		{
			FFlatRun Run(Dt);
			Run.Run(GaitIntent(EMurimHeroGait::Sprint), 1.0);
			Run.Step(GaitIntent(EMurimHeroGait::Sprint, Turn));
			const FMurimHeroMotion& M = Run.Model.GetMotion();
			const double Torso = MurimCoreMath::ShortestAngleDeltaDeg(0.0, M.TorsoYawDeg);
			const double Legs = MurimCoreMath::ShortestAngleDeltaDeg(0.0, M.FacingYawDeg);
			TestTrue(At(*FString::Printf(TEXT("T-CORE-23 torso %.1f, legs %.1f for %.0f"), Torso, Legs, Turn), Dt),
			         Torso * Turn > 0.0 && FMath::Abs(Torso) > FMath::Abs(Legs) + 1.0);
		}
	}
	return !HasAnyErrors();
}

// T-CORE-23: A new pivot tells the pose which way to plant even while the torso is unwinding the previous turn.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPivotSideTest, "Murim.Core.Hero.T_CORE_23_PivotAfterOppositeTurn",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroPivotSideTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const double Sign : {-1.0, 1.0})
			{
				FFlatRun Run(Dt);
				Run.Run(GaitIntent(Gait), 1.0);
				Run.Run(GaitIntent(Gait, -90.0 * Sign), 0.1);
				const double Before = Run.Model.GetMotion().FacingYawDeg;
				const FMurimHeroIntent Back = GaitIntent(Gait, Before + Sign * 135.0);
				const FString Case = At(*FString::Printf(TEXT("T-CORE-23 gait %d pivot %.0f after the other turn"),
				                                         static_cast<int32>(Gait), Sign * 135.0),
				                        Dt);
				Run.Step(Back);
				const FMurimHeroMotion& Motion = Run.Model.GetMotion();
				TestTrue(Case + TEXT(": tells the pose at once"),
				         Motion.Phase == EMurimHeroPhase::Pivot && Motion.PivotTurnSign == Sign);
				Run.Run(Back, 0.2);
				const double Turn = MurimCoreMath::ShortestAngleDeltaDeg(Before, Motion.FacingYawDeg);
				TestTrue(Case + TEXT(": hips follow the plant"), Motion.PivotTurnSign == Sign && Sign * Turn > 0.0);
				Run.Run(Back, 0.6);
				TestEqual(Case + TEXT(": clears the sign on exit"), Motion.PivotTurnSign, 0.0);
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-23: A sharp corner costs a walk part of its pace for a moment. The turn itself begins on the first step.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCornerPaceTest, "Murim.Core.Hero.T_CORE_23_SlowsRoundACornerAtAWalk",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroCornerPaceTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (const double Turn : {-180.0, -90.0, 20.0, 90.0, 180.0})
		{
			FFlatRun Run(Dt);
			Run.Run(GaitIntent(EMurimHeroGait::Walk), 1.0);
			const double Set = Run.Model.GetSetSpeedCmPerSec(EMurimHeroGait::Walk);
			Run.Step(GaitIntent(EMurimHeroGait::Walk, Turn));
			const double First = AngleApart(Run.Model.GetMotion().FacingYawDeg, 0.0);
			double Slowest = Set;
			double HardestStop = 0.0;
			double Before = Run.Model.GetMotion().SpeedCmPerSec;
			for (double Time = Dt; Time < 0.8; Time += Dt)
			{
				Run.Step(GaitIntent(EMurimHeroGait::Walk, Turn));
				const double Now = Run.Model.GetMotion().SpeedCmPerSec;
				HardestStop = FMath::Max(HardestStop, FMath::Abs(Now - Before) / Dt);
				Slowest = FMath::Min(Slowest, Now);
				Before = Now;
			}
			const FString Case = At(
			    *FString::Printf(TEXT("T-CORE-23 a walk turned %.0f: %.1f deg on the first step, %.0f cm/s at least"),
			                     Turn, First, Slowest),
			    Dt);
			const bool bSharp = FMath::Abs(Turn) > 60.0;
			TestTrue(Case + TEXT(": answers at once"), First > 0.0);
			TestTrue(Case + TEXT(": slows for a sharp corner and only there"),
			         bSharp ? Slowest < 0.9 * Set && Slowest >= 0.55 * Set : Slowest >= Set - 0.01);
			TestTrue(Case + TEXT(": without a jerk"), HardestStop <= 3.01 * Set);
			TestTrue(Case + TEXT(": is back at its pace"), Near(Before, Set, 1.0));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-23: A reversed key while starting, stopping or already pivoting always ends with the hero going that way.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroReverseKeyTest, "Murim.Core.Hero.T_CORE_23_ReversedKeyIsNeverLost",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroReverseKeyTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (int32 Press = 1; Press <= 24; ++Press)
			{
				const double Wait = Press / 30.0;
				FFlatRun Starting(Dt);
				Starting.Run(GaitIntent(Gait), Wait);
				FFlatRun Stopping(Dt);
				Stopping.Run(GaitIntent(Gait), 1.0);
				Stopping.Run(FMurimHeroIntent{}, Wait);
				FFlatRun Pivoting(Dt);
				Pivoting.Run(GaitIntent(Gait, 180.0), 1.0);
				Pivoting.Run(GaitIntent(Gait), Wait);
				for (FFlatRun* Run : {&Starting, &Stopping, &Pivoting})
				{
					const double Set = Run->Model.GetSetSpeedCmPerSec(Gait);
					const double Taken = Run->TimeUntil(GaitIntent(Gait, 180.0), [&](const FMurimHeroMotion& M)
					                                    { return M.VelocityCmPerSec.X < -(Set - 1.0); });
					TestTrue(At(*FString::Printf(TEXT("T-CORE-23 gait %d reversed after %.2f s takes %.3f s"),
					                             static_cast<int32>(Gait), Wait, Taken),
					            Dt),
					         Taken <= 0.70);
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-23: Whatever the player does and the world allows, nothing the body, camera or pose reads ever jumps.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroRandomKeysTest, "Murim.Core.Hero.T_CORE_23_RandomKeysNeverMakeItJump",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroRandomKeysTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		FFlatRun Run(Dt);
		uint32 Seed = 20261226u;
		const auto Roll = [&Seed](uint32 Sides)
		{
			Seed = Seed * 1664525u + 1013904223u;
			return (Seed >> 16) % Sides;
		};
		FMurimHeroIntent Intent;
		int32 Left = 0;
		FMurimHeroMotion Last = Run.Model.GetMotion();
		double Turn[8] = {}; // Fastest change of facing in each phase
		double Torso = 0.0;
		double Push = 0.0;
		double Stride = 0.0;
		for (double Time = 0.0; Time < 900.0; Time += Dt)
		{
			if (--Left <= 0)
			{
				Left = 1 + static_cast<int32>(Roll(24) / 60.0 / Dt);
				const uint32 Gait = Roll(4);
				Intent = Gait == 0 ? FMurimHeroIntent{} : Toward(Roll(24) * 15.0, Gait == 1, Gait == 2);
				Intent.bJumpPressed = Roll(20) == 0;
				Run.Ground.bStairs = Roll(5) == 0;
				Run.Ground.TreadDepthCm = 26.0 + Roll(20);
			}
			Run.Step(Intent);
			Intent.bJumpPressed = false;
			const FMurimHeroMotion& M = Run.Model.GetMotion();
			double& Fastest = Turn[static_cast<int32>(M.Phase)];
			Fastest = FMath::Max(Fastest, AngleApart(M.FacingYawDeg, Last.FacingYawDeg) / Dt);
			Torso = FMath::Max(Torso, AngleApart(M.TorsoYawDeg, Last.TorsoYawDeg) / Dt);
			// A landing on 20 cm/s or less simply stands. Everything else is the legs' own push.
			const double Change = Size2D(FMurimVec2{M.VelocityCmPerSec.X - Last.VelocityCmPerSec.X,
			                                        M.VelocityCmPerSec.Y - Last.VelocityCmPerSec.Y});
			Push = FMath::Max(Push, (M.bGrounded != Last.bGrounded ? FMath::Max(Change - 20.0, 0.0) : Change) / Dt);
			const double Step = FMath::Abs(M.Stride01 - Last.Stride01);
			Stride = M.bGrounded && Last.bGrounded ? FMath::Max(Stride, FMath::Min(Step, 1.0 - Step) / Dt) : Stride;
			Last = M;
		}
		for (int32 Phase = 0; Phase < 8; ++Phase)
		{
			TestTrue(At(*FString::Printf(TEXT("T-CORE-23 phase %d turns at %.0f deg/s"), Phase, Turn[Phase]), Dt),
			         Turn[Phase] <= 1201.0);
		}
		TestTrue(At(*FString::Printf(TEXT("T-CORE-23 torso turns at %.0f deg/s"), Torso), Dt), Torso <= 1560.0);
		// The hardest push is a full sprint carried round at the sprint turn rate while it changes speed.
		TestTrue(At(*FString::Printf(TEXT("T-CORE-23 velocity changes at %.0f cm/s2"), Push), Dt), Push <= 5200.0);
		TestTrue(At(*FString::Printf(TEXT("T-CORE-23 stride moves at %.1f a second"), Stride), Dt), Stride <= 6.001);
	}
	return !HasAnyErrors();
}

// T-CORE-24: Jump height 55 cm and 0.67 s within 5%. Every press inside the early and late windows jumps. No lockout.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroJumpTest, "Murim.Core.Hero.T_CORE_24_JumpAndItsWindows",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroJumpTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		FMurimHeroIntent Press = GaitIntent(EMurimHeroGait::Jog);
		const FMurimHeroIntent Go = Press;
		Press.bJumpPressed = true;
		FFlatRun Run(Dt);
		Run.Run(Go, 0.5);
		Run.Step(Press);
		TestTrue(At(TEXT("T-CORE-24 leaves the ground on the press"), Dt), Run.Model.GetMotion().bJumpStarted);
		const double Air = Dt + Run.TimeUntil(Go, [&](const FMurimHeroMotion&) { return Run.Ground.bGrounded; });
		TestTrue(At(*FString::Printf(TEXT("T-CORE-24 top %.2f cm"), Run.Top), Dt), Near(Run.Top, 55.0, 0.05 * 55.0));
		TestTrue(At(*FString::Printf(TEXT("T-CORE-24 %.3f s in the air"), Air), Dt), Near(Air, 0.67, 0.05 * 0.67));
		Run.Step(Press);
		TestTrue(At(TEXT("T-CORE-24 no landing lockout"), Dt), Run.Model.GetMotion().bJumpStarted);

		for (int32 EarlyMs = 0; EarlyMs <= 300; EarlyMs += 10)
		{
			FFlatRun Early(Dt);
			Early.Step(Press);
			int32 Jumps = 0;
			const int32 PressStep = FMath::RoundToInt32((0.67 - 0.001 * EarlyMs) / Dt);
			for (int32 Idx = 1; Idx < FMath::RoundToInt32(1.0 / Dt); ++Idx)
			{
				Early.Step(Idx == PressStep ? Press : Go);
				Jumps += Early.Model.GetMotion().bJumpStarted ? 1 : 0;
			}
			const double AheadSec = 0.67 - PressStep * Dt;
			if (AheadSec <= 0.15 || AheadSec > 0.15 + 2.0 * Dt + 0.001)
			{
				TestEqual(At(*FString::Printf(TEXT("T-CORE-24 pressed %.3f s before landing"), AheadSec), Dt), Jumps,
				          AheadSec <= 0.15 ? 1 : 0);
			}
		}
		for (int32 LateMs = 0; LateMs <= 200; LateMs += 10)
		{
			FFlatRun Late(Dt);
			Late.Run(Go, 0.5);
			Late.FloorZ = -1.0e6;
			Late.Ground.bGrounded = false;
			const int32 Steps = FMath::FloorToInt32(0.001 * LateMs / Dt + 1.0e-6);
			for (int32 Idx = 0; Idx < Steps; ++Idx)
			{
				Late.Step(Go);
			}
			Late.Step(Press);
			const double AfterSec = Steps * Dt;
			if (AfterSec <= 0.10 || AfterSec > 0.10 + Dt + 0.001)
			{
				TestEqual(At(*FString::Printf(TEXT("T-CORE-24 pressed %.3f s after the edge"), AfterSec), Dt),
				          Late.Model.GetMotion().bJumpStarted, AfterSec <= 0.10);
			}
			Late.Step(Press);
			TestFalse(TEXT("T-CORE-24 no second jump in the air"),
			          AfterSec <= 0.10 && Late.Model.GetMotion().bJumpStarted);
		}
	}
	return !HasAnyErrors();
}

// T-CORE-24: A sprint carries through a jump. The air gives 5 m/s2 of steering and landing never slows the legs.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAirTest, "Murim.Core.Hero.T_CORE_24_SpeedCarriesThroughAJump",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroAirTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		FMurimHeroIntent Go = GaitIntent(EMurimHeroGait::Sprint);
		FMurimHeroIntent Press = Go;
		Press.bJumpPressed = true;
		FFlatRun Run(Dt);
		Run.Run(Go, 1.0);
		Run.Step(Press);
		double Slowest = 1.0e6;
		bool bRose = false;
		bool bFell = false;
		bool bLanded = false;
		for (double Time = 0.0; Time < 1.0; Time += Dt)
		{
			Run.Step(Go);
			const FMurimHeroMotion& M = Run.Model.GetMotion();
			Slowest = FMath::Min(Slowest, M.SpeedCmPerSec);
			bRose |= M.Phase == EMurimHeroPhase::Rise;
			bFell |= bRose && M.Phase == EMurimHeroPhase::Fall;
			bLanded |= bFell && M.Phase == EMurimHeroPhase::Land;
		}
		TestTrue(At(*FString::Printf(TEXT("T-CORE-24 slowest %.1f"), Slowest), Dt), Slowest > 589.0);
		TestTrue(At(TEXT("T-CORE-24 rise, fall, land"), Dt), bLanded);
		TestTrue(TEXT("T-CORE-24 landing speed"), Near(Run.Model.GetMotion().LandSpeedCmPerSec, 328.0, 40.0));

		FFlatRun Standing(Dt);
		Press = GaitIntent(EMurimHeroGait::Jog, 90.0);
		Press.bJumpPressed = true;
		Standing.Step(Press);
		Press.bJumpPressed = false;
		Standing.Run(Press, 0.4);
		TestTrue(At(TEXT("T-CORE-24 air control"), Dt),
		         Near(Standing.Model.GetMotion().SpeedCmPerSec, 500.0 * (0.4 + Dt), 5.0));
	}
	return !HasAnyErrors();
}

// T-CORE-24: Telling the model of a landing at once changes when the motion says so, and nothing else: the same path,
// the same jumps out of every early press, at every time step.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLandingFrameTest, "Murim.Core.Hero.T_CORE_24_LandingIsKnownInItsFrame",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroLandingFrameTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (int32 PressStep = 0; PressStep < FMath::RoundToInt32(0.9 / Dt); ++PressStep)
		{
			for (int32 Keys = 0; Keys < 4; ++Keys)
			{
				FFlatRun Late(Dt);
				FFlatRun Now(Dt);
				Now.bTellLanding = true;
				int32 Jumps[2] = {};
				double Apart = 0.0;
				double SpeedApart = 0.0;
				int32 FramesLate = 0;
				for (int32 Idx = 0; Idx < FMath::RoundToInt32(1.6 / Dt); ++Idx)
				{
					// Held, let go in the air, pressed again as she lands, and turned back in the air.
					const double Time = Idx * Dt;
					FMurimHeroIntent Intent = GaitIntent(EMurimHeroGait::Jog, Keys == 3 && Time > 0.5 ? 180.0 : 0.0);
					if ((Keys == 1 && Time > 0.5) || (Keys == 2 && Time > 0.4 && Time < 0.97))
					{
						Intent = FMurimHeroIntent{};
					}
					Intent.bJumpPressed =
					    Idx == FMath::RoundToInt32(0.3 / Dt) || Idx == FMath::RoundToInt32(0.3 / Dt) + PressStep;
					Late.Step(Intent);
					Now.Step(Intent);
					Jumps[0] += Late.Model.GetMotion().bJumpStarted ? 1 : 0;
					Jumps[1] += Now.Model.GetMotion().bJumpStarted ? 1 : 0;
					Apart = FMath::Max(Apart, Size2D(FMurimVec2{Late.Pos.X - Now.Pos.X, Late.Pos.Y - Now.Pos.Y}));
					SpeedApart = FMath::Max(SpeedApart, FMath::Abs(Late.Model.GetMotion().SpeedCmPerSec -
					                                               Now.Model.GetMotion().SpeedCmPerSec));
					FramesLate += Now.Ground.bGrounded != Now.Model.GetMotion().bGrounded ? 1 : 0;
				}
				const FString Case = At(
				    *FString::Printf(TEXT("T-CORE-24 second press %.3f s later, keys %d"), PressStep * Dt, Keys), Dt);
				TestEqual(Case + TEXT(": as many jumps"), Jumps[1], Jumps[0]);
				TestTrue(Case + FString::Printf(TEXT(": %.4f cm and %.4f cm/s apart"), Apart, SpeedApart),
				         Apart < 1.0e-6 && SpeedApart < 1.0e-6);
				TestEqual(Case + TEXT(": frames that say it late"), FramesLate, 0);
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-25: On stairs the speed is treads per step x steps per second x tread depth, eased on and off, up and down.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStairsTest, "Murim.Core.Hero.T_CORE_25_StairSpeedAndStride",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroStairsTest::RunTest(const FString& Parameters)
{
	const FMurimHeroMovementConfig C;
	const struct
	{
		EMurimHeroGait Gait;
		double Treads, StepsPerSec;
	} Rows[] = {{EMurimHeroGait::Walk, C.StairWalkTreadsPerStep, C.StairWalkStepsPerSec},
	            {EMurimHeroGait::Jog, C.StairJogTreadsPerStep, C.StairJogStepsPerSec},
	            {EMurimHeroGait::Sprint, C.StairSprintTreadsPerStep, C.StairSprintStepsPerSec}};
	for (const double Dt : TimeSteps)
	{
		for (const auto& Row : Rows)
		{
			for (const double Rise : {17.9, -17.9})
			{
				FFlatRun Run(Dt);
				Run.Run(GaitIntent(Row.Gait), 1.0);
				Run.Ground.bStairs = true;
				Run.Ground.TreadDepthCm = 29.5;
				Run.Ground.RiseCm = Rise;
				double Last = Run.Model.GetMotion().SpeedCmPerSec;
				double Sharpest = 0.0;
				for (double Time = 0.0; Time < 0.5; Time += Dt)
				{
					Run.Step(GaitIntent(Row.Gait));
					Sharpest = FMath::Max(Sharpest, FMath::Abs(Run.Model.GetMotion().SpeedCmPerSec - Last) / Dt);
					Last = Run.Model.GetMotion().SpeedCmPerSec;
				}
				const double Wanted = Row.Treads * Row.StepsPerSec * 29.5;
				const double FromCm = Run.TravelCm;
				const double FromStrides = Run.Strides;
				Run.Run(GaitIntent(Row.Gait), 6.0);
				const double Speed = (Run.TravelCm - FromCm) / 6.0;
				const double TreadsPerStep = (Run.TravelCm - FromCm) / 29.5 / (2.0 * (Run.Strides - FromStrides));
				TestTrue(At(*FString::Printf(TEXT("T-CORE-25 %.1f of %.1f cm/s"), Speed, Wanted), Dt),
				         Near(Speed, Wanted, 0.03 * Wanted));
				TestTrue(At(*FString::Printf(TEXT("T-CORE-25 %.3f treads a step"), TreadsPerStep), Dt),
				         Near(TreadsPerStep, Row.Treads, 0.05 * Row.Treads));
				TestTrue(TEXT("T-CORE-25 eased on"),
				         Sharpest <= 1.55 * (Run.Model.GetConfig().SprintSpeedCmPerSec) / 0.3);
				const FMurimHeroMotion& M = Run.Model.GetMotion();
				TestTrue(TEXT("T-CORE-25 reports the flight"), M.bStairs && Near(M.TreadDepthCm, 29.5, 0.1) &&
				                                                   Near(M.RiseCm, Rise, 0.1) &&
				                                                   Near(M.TreadsPerStep, Row.Treads, 0.01));
				Run.Ground.bStairs = false;
				Run.Run(GaitIntent(Row.Gait), 0.4);
				TestTrue(At(TEXT("T-CORE-25 back to the flat speed"), Dt),
				         Near(Run.Model.GetMotion().SpeedCmPerSec, Run.Model.GetSetSpeedCmPerSec(Row.Gait), 1.0));
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-26: The stride follows the ground really covered, and a stop or a pivot brakes on the strike of the named
// foot.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStrideTest, "Murim.Core.Hero.T_CORE_26_StrideFollowsTheGround",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroStrideTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		FMurimHeroLocomotionModel Half;
		const FMurimHeroIntent Go = GaitIntent(EMurimHeroGait::Jog);
		double Strides = 0.0;
		for (double Time = 0.0; Time < 5.0; Time += Dt)
		{
			const double Before = Half.Step(Dt, Go, FMurimHeroGround{}).Stride01;
			const FMurimVec2 Mean = Half.GetStepVelocity();
			Half.CommitResolved(FMurimVec2{0.5 * Mean.X, 0.5 * Mean.Y}, 0.0, Dt);
			const double Gained = Half.GetMotion().Stride01 - Before;
			Strides += Gained < 0.0 ? Gained + 1.0 : Gained;
		}
		TestTrue(At(*FString::Printf(TEXT("T-CORE-26 %.2f strides at half the ground"), Strides), Dt),
		         Near(Strides, 3.75, 0.2));

		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (int32 Extra = 0; Extra < 20; ++Extra)
			{
				FFlatRun Run(Dt);
				Run.Run(GaitIntent(Gait), 0.5 + Extra / 30.0);
				const double From = Run.Strides;
				bool bNamedLeft = true;
				Run.TimeUntil(FMurimHeroIntent{},
				              [&](const FMurimHeroMotion& M)
				              {
					              bNamedLeft = M.Phase == EMurimHeroPhase::Stop ? M.bPlantLeft : bNamedLeft;
					              return M.Phase == EMurimHeroPhase::Idle;
				              });
				const FMurimHeroMotion& M = Run.Model.GetMotion();
				TestTrue(At(*FString::Printf(TEXT("T-CORE-26 stops on the %s strike, at %.3f"),
				                             bNamedLeft ? TEXT("left") : TEXT("right"), M.Stride01),
				            Dt),
				         Near(M.Stride01, bNamedLeft ? 0.0 : 0.5, 1.0e-6));
				TestTrue(At(*FString::Printf(TEXT("T-CORE-26 %.2f strides to stop"), Run.Strides - From), Dt),
				         Run.Strides - From > -0.13 && Run.Strides - From < 0.65);
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-26: The same keys end in the same place at every time step.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroTimeStepTest, "Murim.Core.Hero.T_CORE_26_SameWalkAtEveryTimeStep",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroTimeStepTest::RunTest(const FString& Parameters)
{
	FMurimVec2 Ends[UE_ARRAY_COUNT(TimeSteps)];
	double Strides[UE_ARRAY_COUNT(TimeSteps)] = {};
	for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(TimeSteps); ++Idx)
	{
		FFlatRun Run(TimeSteps[Idx]);
		Run.Run(GaitIntent(EMurimHeroGait::Sprint, 20.0), 0.8);
		Run.Run(GaitIntent(EMurimHeroGait::Jog, 100.0), 0.6);
		Run.Run(GaitIntent(EMurimHeroGait::Sprint, -70.0), 0.9);
		Run.Run(FMurimHeroIntent{}, 0.1);
		Run.Run(GaitIntent(EMurimHeroGait::Walk, 0.0), 1.0);
		Run.Run(FMurimHeroIntent{}, 0.4);
		Ends[Idx] = Run.Pos;
		Strides[Idx] = Run.Strides;
	}
	for (int32 Idx = 1; Idx < UE_ARRAY_COUNT(TimeSteps); ++Idx)
	{
		const double Apart = Size2D(FMurimVec2{Ends[Idx].X - Ends[0].X, Ends[Idx].Y - Ends[0].Y});
		TestTrue(FString::Printf(TEXT("T-CORE-26 ends %.2f cm apart"), Apart), Apart < 2.0);
		TestTrue(FString::Printf(TEXT("T-CORE-26 strides %.3f and %.3f"), Strides[Idx], Strides[0]),
		         Near(Strides[Idx], Strides[0], 0.05));
	}
	return !HasAnyErrors();
}

// T-CORE-26: Turning back during a pivot must not cost an extra frame of braking or change the planting foot.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPivotCancelTest, "Murim.Core.Hero.T_CORE_26_InterruptedTurnsAtEveryTimeStep",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroPivotCancelTest::RunTest(const FString& Parameters)
{
	using EGait = EMurimHeroGait;
	const struct
	{
		EGait Start, Turn, Finish;
		double YawDeg, HoldSec;
	} Cases[] = {{EGait::Jog, EGait::Jog, EGait::Jog, 180.0, 5.0 / 30.0},
	             {EGait::Sprint, EGait::Jog, EGait::Sprint, -180.0, 0.2},
	             {EGait::Sprint, EGait::Sprint, EGait::Sprint, 135.0, 7.0 / 30.0},
	             {EGait::Sprint, EGait::Sprint, EGait::Sprint, -135.0, 0.4},
	             {EGait::Walk, EGait::Walk, EGait::Idle, -105.0, 0.8}};
	for (const auto& Row : Cases)
	{
		const auto AtRate = [&Row](double Dt)
		{
			FFlatRun Run(Dt);
			Run.Run(GaitIntent(Row.Start), 1.0);
			Run.Run(GaitIntent(Row.Turn, Row.YawDeg), Row.HoldSec);
			Run.Run(Row.Finish == EGait::Idle ? FMurimHeroIntent{} : GaitIntent(Row.Finish), 1.0);
			return Run;
		};
		const FFlatRun Reference = AtRate(TimeSteps[0]);
		for (int32 Idx = 1; Idx < UE_ARRAY_COUNT(TimeSteps); ++Idx)
		{
			const FFlatRun Run = AtRate(TimeSteps[Idx]);
			const double Gap = Size2D(FMurimVec2{Run.Pos.X - Reference.Pos.X, Run.Pos.Y - Reference.Pos.Y});
			const FString Case =
			    At(*FString::Printf(TEXT("T-CORE-26 %.0f degrees for %.3f s"), Row.YawDeg, Row.HoldSec), Run.Dt);
			TestTrue(Case + FString::Printf(TEXT(": %.3f cm apart"), Gap), Gap < 2.0);
			TestTrue(Case + TEXT(": same steps"), Near(Run.Strides, Reference.Strides, 0.05));
		}
	}
	return !HasAnyErrors();
}

// T-CORE-26: The walk toggle survives stairs, a jump and a reset. A wall stops the legs and lets go at once.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWalkToggleTest, "Murim.Core.Hero.T_CORE_26_WalkToggleResetAndWalls",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroWalkToggleTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		FMurimHeroIntent Walk = GaitIntent(EMurimHeroGait::Walk);
		FFlatRun Run(Dt);
		Run.Run(Walk, 0.5);
		Run.Ground.bStairs = true;
		Run.Ground.TreadDepthCm = 29.5;
		Run.Run(Walk, 1.0);
		Run.Ground.bStairs = false;
		Walk.bJumpPressed = true;
		Run.Step(Walk);
		Walk.bJumpPressed = false;
		Run.Run(Walk, 1.5);
		TestTrue(TEXT("T-CORE-26 still walking"), Run.Model.GetMotion().bWalkToggled &&
		                                              Run.Model.GetMotion().Gait == EMurimHeroGait::Walk &&
		                                              Near(Run.Model.GetMotion().SpeedCmPerSec, 140.0, 1.0));
		Run.Model.Reset(-26.0);
		const FMurimHeroMotion Rest = Run.Model.GetMotion();
		TestTrue(TEXT("T-CORE-26 reset stands, faces and keeps the toggle"),
		         Rest.bWalkToggled && Rest.SpeedCmPerSec == 0.0 && Rest.Phase == EMurimHeroPhase::Idle &&
		             Near(Rest.FacingYawDeg, -26.0, 1.0e-6) && Near(Rest.TorsoYawDeg, -26.0, 1.0e-6));
		const FMurimHeroMotion& Paused = Run.Model.Step(0.0, Walk, FMurimHeroGround{});
		TestTrue(TEXT("T-CORE-26 no time, no change"),
		         Paused.SpeedCmPerSec == 0.0 && Size2D(Run.Model.GetStepVelocity()) == 0.0);

		FMurimHeroLocomotionModel Wall;
		const FMurimHeroIntent Go = GaitIntent(EMurimHeroGait::Sprint);
		for (double Time = 0.0; Time < 1.0; Time += Dt)
		{
			Wall.Step(Dt, Go, FMurimHeroGround{});
			Wall.CommitResolved(Time < 0.5 ? Wall.GetStepVelocity() : FMurimVec2{}, 0.0, Dt);
		}
		Wall.Step(Dt, Go, FMurimHeroGround{});
		TestTrue(At(TEXT("T-CORE-26 stands at a wall"), Dt),
		         Wall.GetMotion().Phase == EMurimHeroPhase::Idle && Wall.GetMotion().SpeedCmPerSec == 0.0);
		double Free = 0.0;
		while (Wall.GetMotion().SpeedCmPerSec < 589.0 && Free < 2.0)
		{
			Wall.CommitResolved(Wall.GetStepVelocity(), 0.0, Dt);
			Wall.Step(Dt, Go, FMurimHeroGround{});
			Free += Dt;
		}
		TestTrue(At(*FString::Printf(TEXT("T-CORE-26 off again in %.3f s"), Free), Dt), Free <= 0.45);
	}
	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

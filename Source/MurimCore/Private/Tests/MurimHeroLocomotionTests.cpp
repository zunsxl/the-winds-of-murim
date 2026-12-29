#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimCoreMath.h"
#include "MurimHeroLocomotionModel.h"
#include <limits>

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
		Model.Step(Dt, Intent, Ground, GoesOnCm);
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
	double GoesOnCm = -1.0;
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSpeedTest, "MurimCore.Hero.T_CORE_21_SpeedAndRhythm",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroGaitChangeTest, "MurimCore.Hero.T_CORE_21_GaitChangeEases",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCornerGaitTest, "MurimCore.Hero.T_CORE_21_GaitChangeInATurn",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStartStopTest, "MurimCore.Hero.T_CORE_22_StartStopReverse",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroTurnTest, "MurimCore.Hero.T_CORE_23_TurnsWithoutGliding",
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
					         Lead <= Run.Model.GetConfig().TorsoLeadMaxDeg + 0.01 &&
					             (FMath::Abs(Turn) < 45.0 || Lead >= 10.0));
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroTorsoTest, "MurimCore.Hero.T_CORE_23_TorsoLeads", GMurimHeroMoveTestFlags)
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

// T-CORE-23: Setting off to the side at a run she comes round in one push. She does not wait at a walk's slow turn.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSideStartTest, "MurimCore.Hero.T_CORE_23_ComesRoundInOnePush",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroSideStartTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (const double Turn : {-90.0, 90.0})
		{
			const auto Round = [Turn](const FMurimHeroMotion& M) { return AngleApart(M.FacingYawDeg, Turn) < 1.0; };
			struct FRow
			{
				EMurimHeroGait Gait;
				double RunSec; // Before the turn
				double LeastSec;
				double MostSec;
			};
			for (const FRow& Row :
			     {FRow{EMurimHeroGait::Jog, 0.0, 0.0, 0.145}, FRow{EMurimHeroGait::Sprint, 0.0, 0.0, 0.145},
			      FRow{EMurimHeroGait::Jog, 1.0, 0.0, 0.155}, FRow{EMurimHeroGait::Sprint, 1.0, 0.0, 0.225},
			      FRow{EMurimHeroGait::Walk, 1.0, 0.3, 0.45}})
			{
				FFlatRun Run(Dt);
				Run.Run(GaitIntent(Row.Gait), Row.RunSec);
				const double Sec = Run.TimeUntil(GaitIntent(Row.Gait, Turn), Round);
				const FString Case =
				    FString::Printf(TEXT("T-CORE-23 gait %d, %.0f deg after %.1f s at 1/%.0f: round after %.3f s"),
				                    static_cast<int32>(Row.Gait), Turn, Row.RunSec, 1.0 / Dt, Sec);
				AddInfo(Case);
				TestTrue(Case, Sec >= Row.LeastSec && Sec <= Row.MostSec + Dt);
			}
		}
	}
	return !HasAnyErrors();
}

/** The pose uses the remaining braking distance, including the first part of a pivot. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroBrakeProjectionTest, "MurimCore.Hero.T_CORE_23_BrakeProjection",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroBrakeProjectionTest::RunTest(const FString&)
{
	for (const double Dt : TimeSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const bool bReverse : {false, true})
			{
				FFlatRun Run(Dt);
				Run.Run(GaitIntent(Gait), 1.0);
				const auto& M = Run.Model.GetMotion();
				const FString Case = At(bReverse ? TEXT("Reversal") : TEXT("Stop"), Dt);
				TestEqual(Case + TEXT(" starts in a steady stride"), M.BrakeLeftSec, 0.0);
				const FMurimHeroIntent Next = bReverse ? GaitIntent(Gait, 180.0) : FMurimHeroIntent{};
				Run.Step(Next);
				TestTrue(Case + TEXT(" publishes the deceleration immediately"), M.BrakeLeftSec > Dt);
				const double AtRestCm = Run.Pos.X + M.SpeedCmPerSec * M.BrakeLeftSec * 0.5;
				for (int32 Frame = 0; Frame < 1.0 / Dt && M.BrakeLeftSec > 0.0; ++Frame)
				{
					Run.Step(Next);
					const double AimCm = Run.Pos.X + M.SpeedCmPerSec * M.BrakeLeftSec * 0.5;
					TestTrue(Case + TEXT(" predicts the same plant until the drive begins"),
					         FMath::IsNearlyEqual(AimCm, AtRestCm, 0.4));
				}
				Run.Run(Next, 0.8);
				TestEqual(Case + TEXT(" leaves no old braking time"), M.BrakeLeftSec, 0.0);
			}
		}
	}
	return !HasAnyErrors();
}

/** Turn back while the pivot is already under load. The hips must shed their
 *  old speed before they can take the new direction, on either foot. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroReaimTest, "MurimCore.Hero.T_CORE_23_PivotRetarget", GMurimHeroMoveTestFlags)
bool FMurimHeroReaimTest::RunTest(const FString&)
{
	for (const double Dt : TimeSteps)
	{
		for (const double Sign : {-1.0, 1.0})
		{
			FFlatRun Run(Dt);
			const auto& M = Run.Model.GetMotion();
			Run.Run(GaitIntent(EMurimHeroGait::Sprint), 1.0);
			const FMurimHeroIntent Turn = GaitIntent(EMurimHeroGait::Sprint, Sign * 165.0);
			const FMurimHeroIntent Back = GaitIntent(EMurimHeroGait::Sprint, Sign * 20.0);
			Run.Run(Turn, 0.233);
			const double First = M.FacingYawDeg;
			Run.Step(Turn);
			const double Second = M.FacingYawDeg;
			const double In = MurimCoreMath::ShortestAngleDeltaDeg(First, Second) / Dt;
			TestTrue(TEXT("Pivot is in progress at the change"), Sign * In > 500.0);
			Run.Step(Back);
			const double Out = MurimCoreMath::ShortestAngleDeltaDeg(Second, M.FacingYawDeg) / Dt;
			TestTrue(At(TEXT("No one-frame reversal of a full-speed turn"), Dt), FMath::Abs(In - Out) < 1500.0);
			Run.Run(Back, 0.8);
			TestTrue(TEXT("The new request wins"), AngleApart(M.FacingYawDeg, Sign * 20.0) < 1.0);
		}
	}
	return !HasAnyErrors();
}

/** Interrupt a corner just before it reaches a right angle, then come back
 *  across the same line. The answer cannot depend on which shoe was down. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroShortPivotTest, "MurimCore.Hero.T_CORE_23_CutAcrossACorner",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroShortPivotTest::RunTest(const FString&)
{
	for (const double Dt : TimeSteps)
	{
		for (const double Sign : {-1.0, 1.0})
		{
			for (const double Offset : {0.0, 0.30})
			{
				FFlatRun Run(Dt);
				const FMurimHeroMotion& M = Run.Model.GetMotion();
				Run.Run(Toward(0.0), 2.15 + Offset);
				Run.Run(Toward(Sign * 87.0), 0.15);
				const FString Trial = At(*FString::Printf(TEXT("Cut back from %.1f degrees"), M.FacingYawDeg), Dt);
				const double Before = M.FacingYawDeg;
				Run.Run(Toward(-Sign * 90.0), 0.20);
				TestTrue(Trial + TEXT(" turns back across the corner"),
				         M.Phase == EMurimHeroPhase::Pivot && M.PivotTurnSign == -Sign &&
				             Sign * MurimCoreMath::ShortestAngleDeltaDeg(Before, M.FacingYawDeg) < 0.0);
				Run.Run(Toward(Sign * 45.0), 0.25);
				TestTrue(Trial + TEXT(" follows the new diagonal"), AngleApart(M.FacingYawDeg, Sign * 45.0) < 5.0);
			}
		}
	}
	return !HasAnyErrors();
}

// A new reversal can start while the drive of the previous one is still in the pivot phase.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPivotAgainTest, "MurimCore.Hero.T_CORE_23_PivotAgain",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroPivotAgainTest::RunTest(const FString&)
{
	for (const double Dt : TimeSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FFlatRun Run(Dt);
			const FMurimHeroMotion& M = Run.Model.GetMotion();
			Run.Run(GaitIntent(Gait), 1.0);
			const FMurimHeroIntent Back = GaitIntent(Gait, 180.0);
			Run.Step(Back);
			for (int32 I = 0; I < 1.0 / Dt && (M.BrakeLeftSec > 0.0 || M.SpeedCmPerSec < 185.0); ++I)
			{
				Run.Step(Back);
			}
			TestTrue(At(TEXT("She is driving out of a pivot"), Dt),
			         M.Phase == EMurimHeroPhase::Pivot && M.bRoundingPlant && M.SpeedCmPerSec >= 185.0);
			Run.Step(GaitIntent(Gait));
			TestTrue(At(TEXT("The new pivot brakes before rounding its own plant"), Dt),
			         M.Phase == EMurimHeroPhase::Pivot && M.BrakeLeftSec > 0.0 && M.PhaseTimeSec < M.BrakeLeftSec &&
			             !M.bRoundingPlant);
		}
	}
	return !HasAnyErrors();
}

// T-CORE-23: A new pivot tells the pose which way to plant even while the torso is unwinding the previous turn.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPivotSideTest, "MurimCore.Hero.T_CORE_23_PivotAfterOppositeTurn",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroCornerPaceTest, "MurimCore.Hero.T_CORE_23_SlowsRoundACornerAtAWalk",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroReverseKeyTest, "MurimCore.Hero.T_CORE_23_ReversedKeyIsNeverLost",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroRandomKeysTest, "MurimCore.Hero.T_CORE_23_RandomKeysNeverMakeItJump",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroJumpTest, "MurimCore.Hero.T_CORE_24_JumpAndItsWindows",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAirTest, "MurimCore.Hero.T_CORE_24_SpeedCarriesThroughAJump",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLandingFrameTest, "MurimCore.Hero.T_CORE_24_LandingIsKnownInItsFrame",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStairsTest, "MurimCore.Hero.T_CORE_25_StairSpeedAndStride",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStrideTest, "MurimCore.Hero.T_CORE_26_StrideFollowsTheGround",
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
		// At 190 cm/s interpolate the step length between the 1.9 Hz walk and the 3.3 Hz jog.
		TestTrue(At(*FString::Printf(TEXT("T-CORE-26 %.2f strides at half the ground"), Strides), Dt),
		         Near(Strides, 5.7, 0.2));
		TestTrue(At(*FString::Printf(TEXT("T-CORE-26 %.2f steps a second of %.1f cm along a wall"),
		                             Half.GetMotion().StepsPerSec, Half.GetMotion().StepLengthCm),
		            Dt),
		         Near(Half.GetMotion().StepLengthCm, 82.3, 0.5) && Near(Half.GetMotion().StepsPerSec, 2.31, 0.03));
		Half.Step(Dt, Go, FMurimHeroGround{});
		Half.CommitResolved(FMurimVec2{0.5 * Half.GetStepVelocity().X, 0.5 * Half.GetStepVelocity().Y}, 0.0, Dt);
		const double Slid = Half.GetMotion().StepLengthCm;
		double Fastest = 0.0;
		for (double Time = 0.0; Time < 0.5; Time += Dt)
		{
			Half.Step(Dt, Go, FMurimHeroGround{});
			Half.CommitResolved(Half.GetStepVelocity(), 0.0, Dt);
			Fastest = FMath::Max(Fastest, Half.GetMotion().StepsPerSec);
		}
		TestTrue(At(*FString::Printf(TEXT("T-CORE-26 %.2f steps a second where the wall ends"), Fastest), Dt),
		         Fastest <= 3.3 * 1.15 + 0.01);
		TestTrue(At(TEXT("T-CORE-26 past the wall the steps are a jog's again"), Dt),
		         Slid < 90.0 && Near(Half.GetMotion().StepLengthCm, 380.0 / 3.3, 0.1));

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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroTimeStepTest, "MurimCore.Hero.T_CORE_26_SameWalkAtEveryTimeStep",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPivotCancelTest, "MurimCore.Hero.T_CORE_26_InterruptedTurnsAtEveryTimeStep",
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
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWalkToggleTest, "MurimCore.Hero.T_CORE_26_WalkToggleResetAndWalls",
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

// T-CORE-26: She sees a wall and pulls up in front of it with one ordinary stop. With the key held she stays there.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPullsUpTest, "MurimCore.Hero.T_CORE_26_PullsUpInFrontOfAWall",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroPullsUpTest::RunTest(const FString& Parameters)
{
	for (const double Dt : {1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0, 1.0 / 144.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (double WallX = 6.0; WallX < 900.0; WallX += WallX < 100.0 ? 3.0 : 17.0)
			{
				FFlatRun Run(Dt);
				const FMurimHeroIntent Go = GaitIntent(Gait);
				const FString Case = FString::Printf(TEXT("T-CORE-26 gait %d, a wall at %.0f cm, 1/%d s: "),
				                                     static_cast<int32>(Gait), WallX, FMath::RoundToInt32(1.0 / Dt));
				int32 Stops = 0;
				double Hardest = 0.0;
				EMurimHeroPhase Last = EMurimHeroPhase::Idle;
				const auto Press = [&](const FMurimHeroIntent& Intent)
				{
					const double Before = Run.Model.GetMotion().SpeedCmPerSec;
					Run.Ground.WallAheadCm = WallX - Run.Pos.X;
					Run.Step(Intent);
					const FMurimHeroMotion& M = Run.Model.GetMotion();
					Stops += M.Phase == EMurimHeroPhase::Stop && Last != EMurimHeroPhase::Stop ? 1 : 0;
					Hardest = FMath::Max(Hardest, Before - M.SpeedCmPerSec);
					Last = M.Phase;
				};
				for (double Time = 0.0; Time < (Gait == EMurimHeroGait::Walk ? 8.0 : 4.0); Time += Dt)
				{
					Press(Go);
				}
				const double LeftCm = WallX - Run.Pos.X;
				const FMurimHeroMotion& M = Run.Model.GetMotion();
				TestTrue(Case + FString::Printf(TEXT("%.1f cm left"), LeftCm), LeftCm > 3.9 && LeftCm < 29.1);
				TestTrue(Case + TEXT("stands"), M.Phase == EMurimHeroPhase::Idle && M.SpeedCmPerSec == 0.0);
				TestTrue(Case + FString::Printf(TEXT("%d stops"), Stops), Stops <= 1);
				TestTrue(Case + FString::Printf(TEXT("loses %.0f cm/s in a step"), Hardest),
				         Hardest <= 590.0 / 0.25 * Dt * 1.05);
				Press(GaitIntent(Gait, 90.0));
				TestTrue(Case + TEXT("goes when the key points another way"),
				         M.SpeedCmPerSec > 0.0 || M.Phase == EMurimHeroPhase::Pivot);
			}
			// Once she stands there, a camera that swings to and fro does not make her lunge at it.
			for (const double RoomCm : {8.0, 12.0, 18.0, 24.0})
			{
				FFlatRun Run(Dt);
				const double WallX = RoomCm;
				const FString Case = FString::Printf(TEXT("T-CORE-26 gait %d, stands %.0f cm from a wall, 1/%d s: "),
				                                     static_cast<int32>(Gait), RoomCm, FMath::RoundToInt32(1.0 / Dt));
				double Fastest = 0.0;
				for (double Time = 0.0; Time < 6.0; Time += Dt)
				{
					const double SwingDeg = Time < 0.5 ? 0.0 : 22.0 * MurimCoreMath::LutSinDeg(115.0 * (Time - 0.5));
					Run.Ground.WallAheadCm = (WallX - Run.Pos.X) / MurimCoreMath::LutCosDeg(SwingDeg);
					Run.Step(GaitIntent(Gait, SwingDeg));
					Fastest = FMath::Max(Fastest, Run.Model.GetMotion().SpeedCmPerSec);
				}
				TestTrue(Case + FString::Printf(TEXT("moves at %.0f cm/s"), Fastest), Fastest == 0.0);
			}
			// Out of a stand beside it she turns on the spot and does not set off once she faces it.
			for (const double TurnDeg : {30.0, 45.0, 90.0, 150.0})
			{
				FFlatRun Run(Dt);
				const FString Case =
				    FString::Printf(TEXT("T-CORE-26 gait %d, turns %.0f degrees to a wall 20 cm away, 1/%d s: "),
				                    static_cast<int32>(Gait), TurnDeg, FMath::RoundToInt32(1.0 / Dt));
				double Fastest = 0.0;
				for (double Time = 0.0; Time < 2.0; Time += Dt)
				{
					Run.Ground.WallAheadCm = 20.0 - Run.Pos.Y * MurimCoreMath::LutSinDeg(TurnDeg) -
					                         Run.Pos.X * MurimCoreMath::LutCosDeg(TurnDeg);
					Run.Step(GaitIntent(Gait, TurnDeg));
					Fastest = FMath::Max(Fastest, Run.Model.GetMotion().SpeedCmPerSec);
				}
				const FMurimHeroMotion& M = Run.Model.GetMotion();
				TestTrue(Case + FString::Printf(TEXT("%.0f cm/s at most"), Fastest), Fastest <= 41.0);
				TestTrue(Case + FString::Printf(TEXT("stands at %.0f degrees"), M.FacingYawDeg),
				         M.Phase == EMurimHeroPhase::Idle && AngleApart(M.FacingYawDeg, TurnDeg) <= 10.0);
			}
			// Beside a wall she turns to it out of a run, and stands before she has touched it.
			for (double ToWallCm = 10.0; ToWallCm < 200.0; ToWallCm += 4.0)
			{
				FFlatRun Run(Dt);
				Run.Run(GaitIntent(Gait, 90.0), 1.0);
				const double WallX = Run.Pos.X + ToWallCm;
				const FString Case = FString::Printf(TEXT("T-CORE-26 gait %d, a wall %.0f cm beside her, 1/%d s: "),
				                                     static_cast<int32>(Gait), ToWallCm, FMath::RoundToInt32(1.0 / Dt));
				int32 Stops = 0;
				double Fastest = 0.0;
				EMurimHeroPhase Last = EMurimHeroPhase::Steady;
				for (double Time = 0.0; Time < 3.0; Time += Dt)
				{
					Run.Ground.WallAheadCm = WallX - Run.Pos.X;
					Run.Step(GaitIntent(Gait));
					const FMurimHeroMotion& M = Run.Model.GetMotion();
					Stops += M.Phase == EMurimHeroPhase::Stop && Last != EMurimHeroPhase::Stop ? 1 : 0;
					Fastest = WallX - Run.Pos.X < 0.0 ? FMath::Max(Fastest, M.SpeedCmPerSec) : Fastest;
					Last = M.Phase;
				}
				const FMurimHeroMotion& M = Run.Model.GetMotion();
				TestTrue(Case + FString::Printf(TEXT("stands facing it, by %.0f degrees"), M.FacingYawDeg),
				         M.Phase == EMurimHeroPhase::Idle && AngleApart(M.FacingYawDeg, 0.0) <= 10.0);
				TestTrue(Case + FString::Printf(TEXT("%d stops"), Stops), Stops <= 2);
				TestTrue(Case + FString::Printf(TEXT("goes on into it at %.0f cm/s"), Fastest), Fastest <= 60.0);
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-26: Beside a wall she turns to, the stop is as long as the way she goes allows, not the way to that wall.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroStopsBesideTest, "MurimCore.Hero.T_CORE_26_StopsAlongAWall",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroStopsBesideTest::RunTest(const FString& Parameters)
{
	for (const double Dt : TimeSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const double KeyDeg : {15.0, 0.0, -15.0}) // The wall is at 0 degrees and she runs at 90
			{
				for (const double WallCm : {1.0, 4.0, 12.0, 20.0, 30.0, 50.0})
				{
					const FMurimHeroMovementConfig Usually;
					const double StopsInCm = Gait == EMurimHeroGait::Walk  ? 0.5 * 140.0 * Usually.WalkStopSec
					                         : Gait == EMurimHeroGait::Jog ? 0.5 * 380.0 * Usually.JogStopSec
					                                                       : 0.5 * 590.0 * Usually.SprintStopSec;
					if (WallCm > FMath::Max(25.0, StopsInCm))
					{
						continue; // There she has room to turn in first
					}
					for (const double GoesOnCm : {1.0e6, 30.0})
					{
						FFlatRun Run(Dt);
						Run.Run(GaitIntent(Gait, 90.0), 1.0);
						const FMurimHeroMotion& M = Run.Model.GetMotion();
						const double Set = M.SpeedCmPerSec;
						const double FromY = Run.Pos.Y;
						double Seconds = 0.0;
						double Waited =
						    0.0; // At a walk she may still turn for a step or two, until the wall is near enough
						while (M.SpeedCmPerSec > 0.0 && Waited < 1.0)
						{
							Run.Ground.WallAheadCm = WallCm / MurimCoreMath::LutCosDeg(KeyDeg);
							Run.GoesOnCm = GoesOnCm - (Run.Pos.Y - FromY);
							Run.Step(GaitIntent(Gait, KeyDeg));
							// The step that ends the stop already says that she stands.
							Seconds += M.Phase == EMurimHeroPhase::Stop || M.SpeedCmPerSec <= 0.0 ? Dt : 0.0;
							Waited += Dt;
						}
						const FMurimHeroMovementConfig& C = Run.Model.GetConfig();
						const double Usual = Gait == EMurimHeroGait::Walk  ? C.WalkStopSec
						                     : Gait == EMurimHeroGait::Jog ? C.JogStopSec
						                                                   : C.SprintStopSec;
						const double Wanted = FMath::Min(Usual, 2.0 * (GoesOnCm - 4.0) / Set);
						TestTrue(At(*FString::Printf(
						                TEXT("T-CORE-26 gait %d, key at %.0f, %.0f cm to the wall, %.0f cm to go: "
						                     "stops in %.3f s of %.3f, %.1f cm"),
						                static_cast<int32>(Gait), KeyDeg, WallCm, GoesOnCm, Seconds, Wanted,
						                Run.Pos.Y - FromY),
						            Dt),
						         Near(Seconds, Wanted, Dt + 1.0e-6) && Run.Pos.Y - FromY <= GoesOnCm - 3.9);
					}
				}
			}
		}
	}
	return !HasAnyErrors();
}

// T-CORE-26: Full contract & edge coverage for all 12 FMurimHeroLocomotionModel public methods and uncovered branches.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroContractsT26Test, "MurimCore.Hero.T_CORE_26_ContractsAndEdges",
                                 GMurimHeroMoveTestFlags)
bool FMurimHeroContractsT26Test::RunTest(const FString& Parameters)
{
	const double Nan = std::numeric_limits<double>::quiet_NaN();
	const double Inf = std::numeric_limits<double>::infinity();
	constexpr double Dt = 1.0 / 60.0;

	// 1. Config ctor, Configure live update, GetConfig, GetJumpSpeedCmPerSec, GetGravityCmPerSec2 (incl. <0.05 guard)
	FMurimHeroMovementConfig CustomCfg;
	CustomCfg.WalkSpeedCmPerSec = 160.0;
	CustomCfg.JumpHeightCm = 80.0;
	CustomCfg.JumpAirTimeSec = 0.80;
	FMurimHeroLocomotionModel Model(CustomCfg);
	TestEqual(TEXT("T-CORE-26 Config ctor stores WalkSpeed"), Model.GetConfig().WalkSpeedCmPerSec, 160.0);
	TestTrue(TEXT("T-CORE-26 Exact JumpSpeed 4*H/T == 400"), Near(Model.GetJumpSpeedCmPerSec(), 400.0, 1e-6));
	TestTrue(TEXT("T-CORE-26 Exact Gravity 8*H/T^2 == 1000"), Near(Model.GetGravityCmPerSec2(), 1000.0, 1e-6));
	TestEqual(TEXT("T-CORE-26 GetSetSpeed(Walk) reflects custom config"),
	          Model.GetSetSpeedCmPerSec(EMurimHeroGait::Walk), 160.0);
	TestEqual(TEXT("T-CORE-26 GetSetSpeed(Idle) == 0"), Model.GetSetSpeedCmPerSec(EMurimHeroGait::Idle), 0.0);

	// Configure updates live including JumpAirTimeSec < 0.05 floor guard
	FMurimHeroMovementConfig GuardCfg;
	GuardCfg.JumpHeightCm = 50.0;
	GuardCfg.JumpAirTimeSec = 0.01; // clamped to 0.05 -> Jump=4000, Gravity=160000
	Model.Configure(GuardCfg);
	TestEqual(TEXT("T-CORE-26 Configure updates GetConfig JumpHeightCm"), Model.GetConfig().JumpHeightCm, 50.0);
	TestTrue(TEXT("T-CORE-26 JumpAirTimeSec < 0.05 guard on JumpSpeed"),
	         Near(Model.GetJumpSpeedCmPerSec(), 4000.0, 1e-6));
	TestTrue(TEXT("T-CORE-26 JumpAirTimeSec < 0.05 guard on Gravity"),
	         Near(Model.GetGravityCmPerSec2(), 160000.0, 1e-6));
	GuardCfg.JumpAirTimeSec = -1.0;
	Model.Configure(GuardCfg);
	TestTrue(TEXT("T-CORE-26 Negative JumpAirTimeSec guarded on JumpSpeed"),
	         Near(Model.GetJumpSpeedCmPerSec(), 4000.0, 1e-6));
	TestTrue(TEXT("T-CORE-26 Negative JumpAirTimeSec guarded on Gravity"),
	         Near(Model.GetGravityCmPerSec2(), 160000.0, 1e-6));
	GuardCfg.JumpHeightCm = 0.0;
	GuardCfg.JumpAirTimeSec = 0.5;
	Model.Configure(GuardCfg);
	TestEqual(TEXT("T-CORE-26 Zero JumpHeightCm gives 0 Gravity"), Model.GetGravityCmPerSec2(), 0.0);
	FMurimHeroLocomotionModel ZeroJumpCtor(GuardCfg);
	TestEqual(TEXT("T-CORE-26 Zero-jump ctor stores JumpHeightCm == 0"), ZeroJumpCtor.GetConfig().JumpHeightCm, 0.0);
	TestEqual(TEXT("T-CORE-26 Zero-jump ctor gives 0 Gravity"), ZeroJumpCtor.GetGravityCmPerSec2(), 0.0);

	// PivotMinAngleDeg boundary: 119 deg turns smoothly (no pivot), 120.5 deg (just above 120 deg) and 130 deg enter
	// Pivot
	{
		const auto CheckAnglePivot = [&](double TargetYawDeg) -> EMurimHeroPhase
		{
			FMurimHeroLocomotionModel PivotM;
			FMurimHeroIntent RunFwd = GaitIntent(EMurimHeroGait::Jog, 0.0);
			for (int32 F = 0; F < 30; ++F)
			{
				PivotM.Step(Dt, RunFwd, FMurimHeroGround{});
				PivotM.CommitResolved(PivotM.GetStepVelocity(), 0.0, Dt);
			}
			FMurimHeroIntent Turn = GaitIntent(EMurimHeroGait::Jog, TargetYawDeg);
			return PivotM.Step(Dt, Turn, FMurimHeroGround{}).Phase;
		};
		TestNotEqual(TEXT("T-CORE-23 119 deg (< PivotMinAngleDeg) does not trigger Pivot"),
		             static_cast<uint8>(CheckAnglePivot(119.0)), static_cast<uint8>(EMurimHeroPhase::Pivot));
		TestEqual(TEXT("T-CORE-23 120.5 deg (>= PivotMinAngleDeg) triggers Pivot"),
		          static_cast<uint8>(CheckAnglePivot(120.5)), static_cast<uint8>(EMurimHeroPhase::Pivot));
		TestEqual(TEXT("T-CORE-23 130 deg (> PivotMinAngleDeg) triggers Pivot"),
		          static_cast<uint8>(CheckAnglePivot(130.0)), static_cast<uint8>(EMurimHeroPhase::Pivot));
	}

	// 2. Reset: yaw wrap (540, -270, NaN), mid-air/pivot/buffer reset preserving walk toggle
	{
		FMurimHeroLocomotionModel R;
		FMurimHeroIntent WalkJump = GaitIntent(EMurimHeroGait::Walk);
		WalkJump.bJumpPressed = true;
		R.Step(Dt, WalkJump, FMurimHeroGround{});
		TestFalse(TEXT("T-CORE-26 Airborne before Reset"), R.GetMotion().bGrounded);
		TestTrue(TEXT("T-CORE-26 Walk toggle active before Reset"), R.GetMotion().bWalkToggled);

		R.Reset(540.0);
		TestTrue(TEXT("T-CORE-26 Reset wraps 540 -> +-180"), AngleApart(R.GetMotion().FacingYawDeg, 180.0) < 1e-6);
		TestTrue(TEXT("T-CORE-26 Reset grounds hero"), R.GetMotion().bGrounded);
		TestEqual(TEXT("T-CORE-26 Reset zeroes Vertical"), R.GetMotion().VerticalCmPerSec, 0.0);
		TestTrue(TEXT("T-CORE-26 Reset preserves bWalkToggled"), R.GetMotion().bWalkToggled);

		R.Reset(-270.0);
		TestTrue(TEXT("T-CORE-26 Reset wraps -270 -> +90"), Near(R.GetMotion().FacingYawDeg, 90.0, 1e-6));
		R.Reset(Nan);
		TestTrue(TEXT("T-CORE-26 Reset NaN yaw -> 0"), Near(R.GetMotion().FacingYawDeg, 0.0, 1e-6));
		// Buffered jump cleared: idle step does not jump
		R.Step(Dt, FMurimHeroIntent{}, FMurimHeroGround{});
		TestFalse(TEXT("T-CORE-26 Reset clears jump buffer"), R.GetMotion().bJumpStarted);
	}

	// 3. Step edge cases: dt<0, NaN, >0.25 clamp, NaN MoveDir, deadzone <=0.1, bSprint && bWalk
	{
		FMurimHeroLocomotionModel S;
		const FMurimHeroIntent Jog = GaitIntent(EMurimHeroGait::Jog);
		S.Step(-0.05, Jog, FMurimHeroGround{});
		TestEqual(TEXT("T-CORE-26 Step dt<0 returns zero StepVelocity X"), S.GetStepVelocity().X, 0.0);
		TestEqual(TEXT("T-CORE-26 Step dt<0 keeps Speed 0"), S.GetMotion().SpeedCmPerSec, 0.0);
		S.Step(Nan, Jog, FMurimHeroGround{});
		TestEqual(TEXT("T-CORE-26 Step dt=NaN returns zero StepVelocity X"), S.GetStepVelocity().X, 0.0);

		// NaN MoveDir and deadzone <= 0.1 stay Idle
		FMurimHeroIntent NanDir;
		NanDir.MoveDir = FMurimVec2{Nan, 0.0};
		S.Step(Dt, NanDir, FMurimHeroGround{});
		TestEqual(TEXT("T-CORE-26 NaN MoveDir stays Idle"), static_cast<int32>(S.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Idle));

		FMurimHeroIntent TinyDir;
		TinyDir.MoveDir = FMurimVec2{0.08, 0.05}; // len = 0.0943 <= 0.1
		S.Step(Dt, TinyDir, FMurimHeroGround{});
		TestEqual(TEXT("T-CORE-26 Deadzone |MoveDir|<=0.1 stays Idle"), static_cast<int32>(S.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Idle));

		// bSprint && bWalk simultaneously -> Sprint wins while bWalkToggled remains true
		FMurimHeroIntent BothGait = Toward(0.0, true, true);
		S.Step(Dt, BothGait, FMurimHeroGround{});
		TestEqual(TEXT("T-CORE-26 bSprint&&bWalk selects Sprint"), static_cast<int32>(S.GetMotion().Gait),
		          static_cast<int32>(EMurimHeroGait::Sprint));
		TestTrue(TEXT("T-CORE-26 bSprint&&bWalk preserves bWalkToggled"), S.GetMotion().bWalkToggled);

		// dt > 0.25 clamps integration to 0.25 s (exact JogStartSec -> distance == 47.5 cm = StepVelocity.X * 0.5)
		FMurimHeroLocomotionModel ClampDt;
		ClampDt.Step(0.50, Jog, FMurimHeroGround{});
		TestTrue(TEXT("T-CORE-26 dt>0.25 reaches 0.25s Jog speed 380"),
		         Near(ClampDt.GetMotion().SpeedCmPerSec, 380.0, 1e-4));
		TestTrue(TEXT("T-CORE-26 dt>0.25 StepVelocity*dt == 0.25s travel (47.5 cm)"),
		         Near(ClampDt.GetStepVelocity().X * 0.50, 47.5, 1e-3));
	}

	// 4. ReadStairs unusable tread (<10 / NaN), 8% SameTreadShare noise filter, wide-tread flat speed clamp
	{
		FMurimHeroLocomotionModel St;
		FMurimHeroGround G;
		G.bGrounded = true;
		G.bStairs = true;
		G.TreadDepthCm = 5.0; // < 0.5 * StairMinTreadCm (10.0)
		St.Step(Dt, GaitIntent(EMurimHeroGait::Jog), G);
		TestFalse(TEXT("T-CORE-25 TreadDepth<10 rejected"), St.GetMotion().bStairs);

		G.TreadDepthCm = Nan;
		St.Step(Dt, GaitIntent(EMurimHeroGait::Jog), G);
		TestFalse(TEXT("T-CORE-25 TreadDepth=NaN rejected"), St.GetMotion().bStairs);

		G.TreadDepthCm = 25.0;
		St.Step(Dt, GaitIntent(EMurimHeroGait::Jog), G);
		TestTrue(TEXT("T-CORE-25 Valid tread 25 cm accepted"),
		         St.GetMotion().bStairs && Near(St.GetMotion().TreadDepthCm, 25.0, 1e-6));
		TestEqual(TEXT("T-CORE-25 GetSetSpeed(Idle) on stairs == 0"), St.GetSetSpeedCmPerSec(EMurimHeroGait::Idle),
		          0.0);

		// 8% noise filter: 26.5 is +6% <= 8% -> stays 25.0; 28.0 is +12% > 8% -> updates to 28.0
		G.TreadDepthCm = 26.5;
		St.Step(Dt, GaitIntent(EMurimHeroGait::Jog), G);
		TestEqual(TEXT("T-CORE-25 6% tread change filtered as noise"), St.GetMotion().TreadDepthCm, 25.0);
		G.TreadDepthCm = 28.0;
		St.Step(Dt, GaitIntent(EMurimHeroGait::Jog), G);
		TestEqual(TEXT("T-CORE-25 12% tread change updates TreadDepthCm"), St.GetMotion().TreadDepthCm, 28.0);

		// Wide tread (100 cm): stair speed capped at flat speed (140 / 380 / 590)
		G.TreadDepthCm = 100.0;
		St.Step(Dt, GaitIntent(EMurimHeroGait::Sprint), G);
		TestEqual(TEXT("T-CORE-25 Wide tread Walk capped to flat 140"), St.GetSetSpeedCmPerSec(EMurimHeroGait::Walk),
		          140.0);
		TestEqual(TEXT("T-CORE-25 Wide tread Jog capped to flat 380"), St.GetSetSpeedCmPerSec(EMurimHeroGait::Jog),
		          380.0);
		TestEqual(TEXT("T-CORE-25 Wide tread Sprint capped to flat 590"),
		          St.GetSetSpeedCmPerSec(EMurimHeroGait::Sprint), 590.0);
	}

	// 5. ShortHopSec <= 0.08 skips Land phase vs > 0.08 enters Land phase
	{
		FMurimHeroLocomotionModel Hop;
		FMurimHeroGround Gr;
		const FMurimHeroIntent Jog = GaitIntent(EMurimHeroGait::Jog);
		for (int32 i = 0; i < 30; ++i)
		{
			Hop.Step(Dt, Jog, Gr);
			Hop.CommitResolved(Hop.GetStepVelocity(), 0.0, Dt);
		}
		Gr.bGrounded = false;
		for (int32 i = 0; i < 3; ++i) // 0.05 s <= 0.08 s
		{
			Hop.Step(Dt, Jog, Gr);
			Hop.CommitResolved(Hop.GetStepVelocity(), Hop.GetMotion().VerticalCmPerSec, Dt);
		}
		Gr.bGrounded = true;
		Hop.Step(Dt, Jog, Gr);
		TestNotEqual(TEXT("T-CORE-24 Short hop <=0.08s skips Land phase"), static_cast<int32>(Hop.GetMotion().Phase),
		             static_cast<int32>(EMurimHeroPhase::Land));

		// Drop > 0.08 s enters Land phase
		Gr.bGrounded = false;
		for (int32 i = 0; i < 6; ++i) // 0.10 s > 0.08 s
		{
			Hop.Step(Dt, Jog, Gr);
			Hop.CommitResolved(Hop.GetStepVelocity(), Hop.GetMotion().VerticalCmPerSec, Dt);
		}
		Gr.bGrounded = true;
		Hop.Step(Dt, Jog, Gr);
		TestEqual(TEXT("T-CORE-24 Drop >0.08s enters Land phase"), static_cast<int32>(Hop.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Land));
		TestTrue(TEXT("T-CORE-26 Land PhaseAlpha in [0, 1)"),
		         Hop.GetMotion().PhaseAlpha >= 0.0 && Hop.GetMotion().PhaseAlpha < 1.0);
		Hop.Step(Dt, Jog, Gr);
		TestTrue(TEXT("T-CORE-26 Land PhaseAlpha > 0 during landing"), Hop.GetMotion().PhaseAlpha > 0.0);
	}

	// 6. AimPivot cancel (<75 deg), NeedsPivot during Stop (AreHipsAside), PlanSettle BarelyLifted01 (<0.12 pull-back)
	{
		// AimPivot cancel < 75 deg while braking
		FFlatRun Cancel(Dt);
		Cancel.Run(GaitIntent(EMurimHeroGait::Jog, 0.0), 0.6);
		Cancel.Step(GaitIntent(EMurimHeroGait::Jog, 180.0));
		TestEqual(TEXT("T-CORE-23 Entered Pivot on reversal"), static_cast<int32>(Cancel.Model.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Pivot));
		Cancel.Step(GaitIntent(EMurimHeroGait::Jog, 30.0)); // 30 < 75 deg, hips not aside yet -> cancels pivot
		TestNotEqual(TEXT("T-CORE-23 AimPivot <75 deg cancels pivot"),
		             static_cast<int32>(Cancel.Model.GetMotion().Phase), static_cast<int32>(EMurimHeroPhase::Pivot));

		// NeedsPivot during Stop when AreHipsAside() (>45 deg)
		FFlatRun Aside(Dt);
		Aside.Run(GaitIntent(EMurimHeroGait::Sprint, 0.0), 1.0);
		for (int32 i = 0; i < 13; ++i) // ~0.217 s: still braking (<0.25s), hips turned > 45 deg
		{
			Aside.Step(GaitIntent(EMurimHeroGait::Sprint, 180.0));
		}
		TestTrue(TEXT("T-CORE-23 Hips turned > 45 deg while braking"),
		         AngleApart(0.0, Aside.Model.GetMotion().FacingYawDeg) > 45.0 &&
		             Aside.Model.GetMotion().SpeedCmPerSec > 10.0);
		Aside.Step(FMurimHeroIntent{}); // Enter Stop with hips aside
		TestEqual(TEXT("T-CORE-23 Stopped mid-pivot enters Stop phase"),
		          static_cast<int32>(Aside.Model.GetMotion().Phase), static_cast<int32>(EMurimHeroPhase::Stop));
		// Even Walk forward triggers NeedsPivot() because Drive == Stop && AreHipsAside()
		Aside.Step(GaitIntent(EMurimHeroGait::Walk, 0.0));
		TestEqual(TEXT("T-CORE-23 NeedsPivot during Stop resumes Pivot"),
		          static_cast<int32>(Aside.Model.GetMotion().Phase), static_cast<int32>(EMurimHeroPhase::Pivot));

		// PlanSettle BarelyLifted01 (< 0.12 negative pull-back to 0.0)
		FFlatRun Barely(Dt);
		for (int32 i = 0; i < 5; ++i) // short walk start: Stride01 ~ 0.04 < 0.12
		{
			Barely.Step(GaitIntent(EMurimHeroGait::Walk, 0.0));
		}
		const double PreStopStride = Barely.Model.GetMotion().Stride01;
		TestTrue(TEXT("T-CORE-26 Barely lifted Stride01 in (0, 0.12)"), PreStopStride > 0.0 && PreStopStride < 0.12);
		Barely.Run(FMurimHeroIntent{}, 0.3);
		TestTrue(TEXT("T-CORE-26 Barely lifted foot pulls back to left strike 0.0"),
		         Near(Barely.Model.GetMotion().Stride01, 0.0, 1e-6) && Barely.Model.GetMotion().bPlantLeft);
	}

	// 7. CommitResolved edges (NaN/Inf/dt<=0, air deflection, Share>1.05, HeldShare 0.4 / FreeShare 0.6) &
	// CommitLanding
	{
		FMurimHeroLocomotionModel Com;
		const FMurimHeroIntent Jog = GaitIntent(EMurimHeroGait::Jog);
		for (int32 i = 0; i < 30; ++i)
		{
			Com.Step(Dt, Jog, FMurimHeroGround{});
			Com.CommitResolved(Com.GetStepVelocity(), 0.0, Dt);
		}
		// Grounded CommitLanding is a strict no-op
		const double GroundedSpeed = Com.GetMotion().SpeedCmPerSec;
		Com.CommitLanding();
		TestEqual(TEXT("T-CORE-24 Grounded CommitLanding is no-op"), Com.GetMotion().SpeedCmPerSec, GroundedSpeed);

		// CommitResolved NaN/Inf/dt<=0 are strict no-ops
		const double StrideBefore = Com.GetMotion().Stride01;
		Com.Step(Dt, Jog, FMurimHeroGround{});
		Com.CommitResolved(FMurimVec2{Nan, 0.0}, 0.0, Dt);
		Com.CommitResolved(FMurimVec2{0.0, Inf}, 0.0, Dt);
		Com.CommitResolved(FMurimVec2{0.0, 0.0}, Nan, Dt);
		Com.CommitResolved(FMurimVec2{0.0, 0.0}, 0.0, 0.0);
		Com.CommitResolved(FMurimVec2{0.0, 0.0}, 0.0, -Dt);
		TestEqual(TEXT("T-CORE-26 Invalid CommitResolved leaves Stride01 unchanged"), Com.GetMotion().Stride01,
		          StrideBefore);

		// Share > 1.05 clamp: 3x resolved speed cannot advance stride more than 1.05x
		FMurimHeroLocomotionModel ClampA;
		FMurimHeroLocomotionModel ClampB;
		for (int32 i = 0; i < 20; ++i)
		{
			ClampA.Step(Dt, Jog, FMurimHeroGround{});
			ClampA.CommitResolved(ClampA.GetStepVelocity(), 0.0, Dt);
			ClampB.Step(Dt, Jog, FMurimHeroGround{});
			ClampB.CommitResolved(ClampB.GetStepVelocity(), 0.0, Dt);
		}
		const double SA0 = ClampA.GetMotion().Stride01;
		const double SB0 = ClampB.GetMotion().Stride01;
		ClampA.Step(Dt, Jog, FMurimHeroGround{});
		ClampA.CommitResolved(ClampA.GetStepVelocity(), 0.0, Dt);
		ClampB.Step(Dt, Jog, FMurimHeroGround{});
		const FMurimVec2 OverVel{ClampB.GetStepVelocity().X * 3.0, ClampB.GetStepVelocity().Y * 3.0};
		ClampB.CommitResolved(OverVel, 0.0, Dt);
		const double RawGainA = ClampA.GetMotion().Stride01 - SA0;
		const double RawGainB = ClampB.GetMotion().Stride01 - SB0;
		const double GainA = RawGainA < 0.0 ? RawGainA + 1.0 : RawGainA;
		const double GainB = RawGainB < 0.0 ? RawGainB + 1.0 : RawGainB;
		TestTrue(TEXT("T-CORE-26 Share>1.05 clamps stride gain to 1.05x"),
		         GainA > 0.0 && Near(GainB / GainA, 1.05, 1e-4));

		// Air deflection + low-speed CommitLanding (<= 20 cm/s snaps to 0)
		FMurimHeroLocomotionModel Air;
		FMurimHeroIntent JumpJog = Jog;
		JumpJog.bJumpPressed = true;
		Air.Step(Dt, JumpJog, FMurimHeroGround{});
		Air.CommitResolved(FMurimVec2{15.0, 0.0}, -120.0, Dt); // deflected down to 15 cm/s in air
		TestTrue(TEXT("T-CORE-24 Air deflection updates speed to 15"), Near(Air.GetMotion().SpeedCmPerSec, 15.0, 1e-4));
		TestEqual(TEXT("T-CORE-24 Air deflection updates Vertical"), Air.GetMotion().VerticalCmPerSec, -120.0);
		Air.CommitLanding();
		TestTrue(TEXT("T-CORE-24 CommitLanding grounds immediately"), Air.GetMotion().bGrounded);
		TestEqual(TEXT("T-CORE-24 Low-speed <=20 landing snaps Speed to 0"), Air.GetMotion().SpeedCmPerSec, 0.0);

		// HeldShare (0.4) vs FreeShare (0.6) hysteresis
		FMurimHeroLocomotionModel Hold;
		const FMurimHeroIntent Sprint = GaitIntent(EMurimHeroGait::Sprint);
		for (int32 i = 0; i < 12; ++i)
		{
			Hold.Step(Dt, Sprint, FMurimHeroGround{});
			const FMurimVec2 V = Hold.GetStepVelocity();
			Hold.CommitResolved(FMurimVec2{0.3 * V.X, 0.3 * V.Y}, 0.0, Dt); // 0.3 <= 0.4
		}
		Hold.Step(Dt, Sprint, FMurimHeroGround{});
		TestEqual(TEXT("T-CORE-26 Share<=0.4 for >=0.1s enters held Idle"), static_cast<int32>(Hold.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Idle));
		// While held, Share = 0.5 (between 0.4 and 0.6) MUST stay held
		for (int32 i = 0; i < 4; ++i)
		{
			const FMurimVec2 V = Hold.GetStepVelocity();
			Hold.CommitResolved(FMurimVec2{0.5 * V.X, 0.5 * V.Y}, 0.0, Dt);
			Hold.Step(Dt, Sprint, FMurimHeroGround{});
		}
		TestEqual(TEXT("T-CORE-26 Held hysteresis keeps Idle at Share=0.5 <= 0.6"),
		          static_cast<int32>(Hold.GetMotion().Phase), static_cast<int32>(EMurimHeroPhase::Idle));
		// Share = 0.7 > FreeShare (0.6) breaks free
		const FMurimVec2 VFree = Hold.GetStepVelocity();
		Hold.CommitResolved(FMurimVec2{0.7 * VFree.X, 0.7 * VFree.Y}, 0.0, Dt);
		Hold.Step(Dt, Sprint, FMurimHeroGround{});
		TestEqual(TEXT("T-CORE-26 Share>0.6 releases held state into Start"),
		          static_cast<int32>(Hold.GetMotion().Phase), static_cast<int32>(EMurimHeroPhase::Start));
	}

	// 8. GetMotion().PhaseAlpha across Idle, Start, Steady, Stop, Pivot, Rise, Fall
	{
		FFlatRun Phases(Dt);
		TestEqual(TEXT("T-CORE-26 Idle PhaseAlpha == 0"), Phases.Model.GetMotion().PhaseAlpha, 0.0);
		Phases.Step(GaitIntent(EMurimHeroGait::Sprint, 0.0));
		Phases.Step(GaitIntent(EMurimHeroGait::Sprint, 0.0));
		TestEqual(TEXT("T-CORE-26 Start phase active"), static_cast<int32>(Phases.Model.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Start));
		const double StartAlpha = Phases.Model.GetMotion().PhaseAlpha;
		TestTrue(TEXT("T-CORE-26 Start PhaseAlpha in (0, 1)"), StartAlpha > 0.0 && StartAlpha < 1.0);

		Phases.Run(GaitIntent(EMurimHeroGait::Sprint, 0.0), 0.6);
		TestEqual(TEXT("T-CORE-26 Steady PhaseAlpha == 0"), Phases.Model.GetMotion().PhaseAlpha, 0.0);

		Phases.Step(GaitIntent(EMurimHeroGait::Sprint, 180.0));
		Phases.Step(GaitIntent(EMurimHeroGait::Sprint, 180.0));
		TestEqual(TEXT("T-CORE-26 Pivot phase active"), static_cast<int32>(Phases.Model.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Pivot));
		const double PivotAlpha = Phases.Model.GetMotion().PhaseAlpha;
		TestTrue(TEXT("T-CORE-26 Pivot PhaseAlpha in (0, 1)"), PivotAlpha > 0.0 && PivotAlpha < 1.0);

		Phases.Run(GaitIntent(EMurimHeroGait::Sprint, 180.0), 0.8);
		Phases.Step(FMurimHeroIntent{});
		Phases.Step(FMurimHeroIntent{});
		TestEqual(TEXT("T-CORE-26 Stop phase active"), static_cast<int32>(Phases.Model.GetMotion().Phase),
		          static_cast<int32>(EMurimHeroPhase::Stop));
		const double StopAlpha = Phases.Model.GetMotion().PhaseAlpha;
		TestTrue(TEXT("T-CORE-26 Stop PhaseAlpha in (0, 1)"), StopAlpha > 0.0 && StopAlpha < 1.0);

		FMurimHeroIntent JumpUp;
		JumpUp.bJumpPressed = true;
		Phases.Step(JumpUp);
		TestEqual(TEXT("T-CORE-26 Rise PhaseAlpha == 0"), Phases.Model.GetMotion().PhaseAlpha, 0.0);
		Phases.Run(FMurimHeroIntent{}, 0.45);
		TestEqual(TEXT("T-CORE-26 Fall PhaseAlpha == 0"), Phases.Model.GetMotion().PhaseAlpha, 0.0);
	}

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

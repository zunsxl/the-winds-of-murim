#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "MurimCoreMath.h"
#include "MurimResidentMoveModel.h"
#include "MurimResidentStepModel.h"
#include <limits>

/** Everyday movements without an engine (v0.4.0): the feet, which move may follow which, and the data rules. */
namespace MurimResidentMoveTest
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
using EMove = EMurimResidentMove;

/** Level ground, or treads of 18 by 30 cm that climb along +X. */
struct FTreads : IMurimResidentGround
{
	double RiserCm = 0.0;
	double ShiftCm = 0.0; // Clear of an edge, along +X
	double SlopeDeg = 0.0;

	virtual double HeightAt(const FVector& At) const override
	{
		return RiserCm * FMath::FloorToDouble(FMath::Max(0.0, At.X) / 30.0);
	}
	virtual FMurimResidentGround SoleAt(const FVector& At, double, const FMurimResidentShoe&) const override
	{
		return {FVector(At.X + ShiftCm, At.Y, HeightAt(At)), SlopeDeg};
	}
};

/** A body on a line or a curve with a plain gait, or standing. Watches every planted sole. */
struct FWalker
{
	FMurimResidentStepModel Model;
	FMurimResidentStepInput Input;
	FTreads Ground;
	FVector Held[2];
	double HeldYaw[2] = {};
	bool bHeld[2] = {};
	double SlideCm = 0.0;
	double TwistDeg = 0.0;
	double Phase = 0.3;
	int32 BothUp = 0;
	bool bBelow = false;

	FWalker()
	{
		Model.Configure({}, {});
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const double Y = Side == 0 ? -9.0 : 9.0;
			Input.Feet[Side].Rest.PlaceCm = Input.Feet[Side].Now.PlaceCm = FVector(Side == 0 ? 4.0 : -4.0, Y, 0.0);
			Input.Feet[Side].HipCm = FVector(0.0, Y, 86.0);
		}
		Model.Seat(Input, Ground);
	}

	void AskGait(double Speed, double Cycle)
	{
		Input.bGait = Speed > 0.0;
		Phase = FMath::Fmod(Phase + Speed * Input.DeltaSec / Cycle, 1.0);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FMurimResidentFootAsk& Ask = Input.Feet[Side];
			const double U = FMath::Fmod(Phase + (Side == 0 ? 0.0 : 0.5), 1.0);
			const double Y = Side == 0 ? -9.0 : 9.0;
			Ask.bPlanted = !Input.bGait || U <= 0.6;
			Ask.Now.PlaceCm = Input.bGait ? FVector(Cycle * (0.3 - FMath::Min(U, 0.6)), Y, 0.0) : Ask.Rest.PlaceCm;
			Ask.Landing.PlaceCm = FVector(0.3 * Cycle, Y, 0.0);
			Ask.Swing01 = Ask.bPlanted ? 0.0 : (U - 0.6) / 0.4;
			Ask.LeftCm = (1.0 - U) * Cycle;
			Ask.LeftSec = Ask.LeftCm / FMath::Max(20.0, Speed);
			Ask.StrideCm = Cycle;
			Ask.LiftCm = Ask.bPlanted ? 0.0 : 7.0 * MurimCoreMath::LutSinNormalized(0.5 * Ask.Swing01);
		}
	}

	void Watch()
	{
		int32 Up = 0;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimResidentFootPose& Foot = Model.GetFoot(Side);
			bBelow |= Foot.Print.PlaceCm.Z + Foot.LiftCm < Ground.HeightAt(Foot.Print.PlaceCm) - 0.01;
			Up += Foot.bPlanted ? 0 : 1;
			if (Foot.bPlanted && bHeld[Side])
			{
				SlideCm = FMath::Max(SlideCm, FVector::Dist(Foot.Print.PlaceCm, Held[Side]));
				TwistDeg =
				    FMath::Max(TwistDeg, FMath::Abs(FMath::FindDeltaAngleDegrees(Foot.Print.YawDeg, HeldYaw[Side])));
			}
			else if (Foot.bPlanted)
			{
				Held[Side] = Foot.Print.PlaceCm;
				HeldYaw[Side] = Foot.Print.YawDeg;
			}
			bHeld[Side] = Foot.bPlanted;
		}
		BothUp += Up == 2 ? 1 : 0;
	}

	/** Speed and turn rate for a while. */
	void Go(double Seconds, double Speed, double YawRate, double Dt, bool bGait = true, double SideDeg = 0.0)
	{
		for (int32 Frame = 0; Frame < FMath::RoundToInt32(Seconds / Dt); ++Frame)
		{
			Input.DeltaSec = Dt;
			Input.BodyYawDeg += YawRate * Dt;
			Input.YawRateDegPerSec = YawRate;
			Input.YawLeftDeg = FMath::Sign(YawRate) * 40.0;
			const double Way = FMath::DegreesToRadians(Input.BodyYawDeg + SideDeg);
			Input.VelocityCmPerSec = FVector(FMath::Cos(Way), FMath::Sin(Way), 0.0) * Speed;
			Input.BodyCm += Input.VelocityCmPerSec * Dt;
			Input.BodyCm.Z = Ground.HeightAt(Input.BodyCm);
			AskGait(bGait ? Speed : 0.0, 76.0);
			Model.Step(Input, Ground);
			Watch();
		}
	}

	bool IsHome() const
	{
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FVector Local =
			    FRotator(0.0, -Input.BodyYawDeg, 0.0).RotateVector(Model.GetFoot(Side).Print.PlaceCm - Input.BodyCm);
			if (FVector::Dist2D(Local, Input.Feet[Side].Rest.PlaceCm) > 0.65)
			{
				return false;
			}
		}
		return Model.IsSettled();
	}
};
} // namespace MurimResidentMoveTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimStepGaitTest, "MurimCore.Residents.T_CORE_50_Gait", MurimResidentMoveTest::Flags)
bool FMurimStepGaitTest::RunTest(const FString&)
{
	using namespace MurimResidentMoveTest;
	for (const double Dt : {1.0 / 20.0, 1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0})
	{
		for (const double Riser : {0.0, 18.0})
		{
			FWalker Walker;
			Walker.Ground.RiserCm = Riser;
			Walker.Go(1.0, 40.0, 0.0, Dt);
			Walker.Go(2.0, 92.0, 0.0, Dt);
			Walker.Go(1.0, 60.0, 90.0, Dt);
			Walker.Go(1.0, 92.0, -50.0, Dt);
			Walker.Go(1.5, 0.0, 0.0, Dt);
			const FString Who = FString::Printf(TEXT("T-CORE-50 at %.0f fps, risers of %.0f cm"), 1.0 / Dt, Riser);
			TestTrue(
			    FString::Printf(TEXT("%s: slides %.4f cm, twists %.4f deg"), *Who, Walker.SlideCm, Walker.TwistDeg),
			    Walker.SlideCm < 1.0e-6 && Walker.TwistDeg < 1.0e-6);
			TestFalse(Who + TEXT(": a foot goes through the ground"), Walker.bBelow && Riser == 0.0);
			TestTrue(FString::Printf(TEXT("%s: takes %d steps"), *Who, Walker.Model.CountSteps()),
			         Walker.Model.CountSteps() >= 10);
			TestTrue(Who + TEXT(": ends in the stance"), Riser > 0.0 || Walker.IsHome());
		}
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneStepTest, "MurimCore.Residents.T_CORE_50_LaneSteps",
                                 MurimResidentMoveTest::Flags)
bool FMurimLaneStepTest::RunTest(const FString&)
{
	using namespace MurimResidentMoveTest;
	for (double Hz : {20., 30., 60., 90., 120.})
	{
		FWalker Walker;
		Walker.Input.bLane = true;
		const double Dt = 1.0 / Hz;
		Walker.Go(0.2, 0.0, 0.0, Dt);
		const double Height = Walker.Model.GetBodyShiftCm().Z;
		// The path height changes to the next tread under a pair of planted feet.
		// Neither the soles nor the body should jump to it.
		Walker.Input.BodyCm.Z += 18.0;
		Walker.Model.Step(Walker.Input, Walker.Ground);
		Walker.Watch();
		const double Rise = Walker.Model.GetBodyShiftCm().Z + Walker.Input.BodyCm.Z - Height;
		TestTrue(TEXT("A change of root height preserves support"), FMath::Abs(Rise) < 0.01);
		Walker.Ground.RiserCm = 18.0;
		Walker.Go(2.0, 84.0, 0.0, Dt);
		Walker.Go(0.65, 0.0, 170.0, Dt);
		Walker.Go(1.8, 84.0, 45.0, Dt);
		Walker.Go(1.5, 0.0, 0.0, Dt);
		TestTrue(*FString::Printf(TEXT("Continuous support through stair turn at %.0f Hz"), Hz),
		         Walker.BothUp == 0 && !Walker.bBelow && Walker.SlideCm < 1.e-6 && Walker.TwistDeg < 1.e-6 &&
		             Walker.Model.CountSteps() > 8 && Walker.Model.IsSettled());
	}
	// Join a swing that has already played ten percent while the other shoe was up.
	FWalker Joining;
	Joining.Input.bLane = true;
	const double Dt = 1.0 / 120.0;
	Joining.Phase = 0.64 - Dt;
	const FVector Plant = Joining.Model.GetFoot(0).Print.PlaceCm;
	Joining.Go(Dt, 76.0, 0.0, Dt);
	const auto& Foot = Joining.Model.GetFoot(0);
	TestTrue(TEXT("The first stride lifts from the actual plant"),
	         !Foot.bPlanted && Foot.LiftCm < 0.1 && FVector::Dist(Plant, Foot.Print.PlaceCm) < 0.1);
	Joining.Go(20 * Dt, 76.0, 0.0, Dt);
	// A turn moves the prospective landing from a flat tread to a slope in mid-swing.
	Joining.Input.Feet[0].DriftCm.X += 3.0;
	Joining.Ground.SlopeDeg = 20.0;
	double PeakDeg = 0;
	for (int32 Index = 0; Index < 24; ++Index)
	{
		const double Last = Foot.SlopeDeg;
		Joining.Go(Dt, 76.0, 0.0, Dt);
		PeakDeg = FMath::Max(PeakDeg, FMath::Abs(Foot.SlopeDeg - Last));
	}
	TestTrue(TEXT("The sole turns onto the new slope over the remaining swing"),
	         Foot.bPlanted && Foot.SlopeDeg == 20.0 && PeakDeg < 2.0);
	// A ledge moves the foot back towards the planted shoe. Clearing that shoe
	// then puts the landing on the lower stone, six centimetres below the first.
	struct FLedge : FTreads
	{
		double HeightAt(const FVector& At) const override
		{
			return At.Y < 0.0 ? -6.0 : 0.0;
		}
	} Ledge;
	Ledge.ShiftCm = -6.0;
	FWalker Crossing;
	Crossing.Input.bLane = Crossing.Input.bGait = true;
	Crossing.Input.DeltaSec = Dt;
	auto& Ask = Crossing.Input.Feet[0];
	Ask.Landing.PlaceCm = FVector(16, 3, 0);
	const auto& Sole = Crossing.Model.GetFoot(0);
	double PeakCm = 0.0;
	for (int32 Frame = 0; Frame <= 48; ++Frame)
	{
		const double Last = Sole.Print.PlaceCm.Z;
		Ask.bPlanted = Frame == 48;
		Ask.Swing01 = Frame / 48.0;
		Crossing.Model.Step(Crossing.Input, Ledge);
		PeakCm = FMath::Max(PeakCm, FMath::Abs(Sole.Print.PlaceCm.Z - Last));
	}
	TestTrue(TEXT("The shoe approaches the lower landing before contact"),
	         Sole.bPlanted && Sole.Print.PlaceCm.Z == -6.0 && PeakCm < 1.0);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimStepStandingTest, "MurimCore.Residents.T_CORE_50_Standing",
                                 MurimResidentMoveTest::Flags)
bool FMurimStepStandingTest::RunTest(const FString&)
{
	using namespace MurimResidentMoveTest;
	const auto Check = [this](FWalker& Walker, const FString& What)
	{
		Walker.Go(1.6, 0.0, 0.0, 1.0 / 60.0, false);
		TestTrue(FString::Printf(TEXT("T-CORE-50 %s: slides %.4f cm, twists %.4f deg, %d frames on no foot"), *What,
		                         Walker.SlideCm, Walker.TwistDeg, Walker.BothUp),
		         Walker.SlideCm < 1.0e-6 && Walker.TwistDeg < 1.0e-6 && Walker.BothUp == 0);
		TestTrue(TEXT("T-CORE-50 ") + What + TEXT(": both soles end in the stance"), Walker.IsHome());
	};
	{
		FWalker Still;
		Check(Still, TEXT("standing"));
		TestEqual(TEXT("T-CORE-50 nobody shuffles in their stance"), Still.Model.CountSteps(), 0);
	}
	for (const double Rate : {60.0, -120.0, 200.0})
	{
		for (const double Angle : {20.0, 90.0, 180.0})
		{
			FWalker Walker;
			Walker.Go(Angle / FMath::Abs(Rate), 0.0, Rate, 1.0 / 60.0, false);
			Check(Walker, FString::Printf(TEXT("turn by %.0f at %.0f"), Angle, Rate));
		}
	}
	for (const double Side : {0.0, 90.0, 180.0, 270.0})
	{
		FWalker Walker;
		Walker.Go(0.8, 80.0, 0.0, 1.0 / 60.0, false, Side);
		Check(Walker, FString::Printf(TEXT("aside towards %.0f"), Side));
	}
	{
		// On a tread every sole is set down 8 cm beside its place. That is as good as it gets, so nobody keeps trying.
		FWalker Edge;
		Edge.Ground.ShiftCm = 8.0;
		Edge.Go(1.0, 0.0, 90.0, 1.0 / 60.0, false);
		Edge.Go(1.5, 0.0, 0.0, 1.0 / 60.0, false);
		const int32 Steps = Edge.Model.CountSteps();
		Edge.Go(3.0, 0.0, 0.0, 1.0 / 60.0, false);
		TestTrue(FString::Printf(TEXT("T-CORE-50 stands still beside an edge, %d more steps"),
		                         Edge.Model.CountSteps() - Steps),
		         Edge.Model.IsSettled() && Edge.Model.CountSteps() == Steps && Steps > 0);
	}
	FWalker Broken;
	Broken.Input.DeltaSec = std::numeric_limits<double>::quiet_NaN();
	Broken.Model.Step(Broken.Input, Broken.Ground);
	TestTrue(TEXT("T-CORE-50 a frame without a length changes nothing"), Broken.IsHome());
	return !HasAnyErrors();
}

namespace MurimResidentMoveTest
{
FMurimResidentMoveLengths AllMoves()
{
	FMurimResidentMoveLengths Out;
	for (double& Sec : Out.Sec)
	{
		Sec = 1.0;
	}
	for (const EMove Move : {EMove::Eat, EMove::LieDown, EMove::Sleep, EMove::GetUp, EMove::Sweep, EMove::PickUp,
	                         EMove::PutDown, EMove::Loaded})
	{
		Out.bAside[static_cast<int32>(Move)] = true;
	}
	Out.bLoadedNeedsBundle = true;
	return Out;
}

/** The clips in the order in which they come. */
FString Follow(FMurimResidentMoveModel& Model, double Seconds = 8.0)
{
	TArray<FString> Seen{MurimResidentMoves::NameOf(Model.GetClip())};
	int32 Serial = Model.GetSerial();
	for (double Now = 0.0; Now < Seconds; Now += 0.05)
	{
		Model.Step(0.05);
		if (Model.GetSerial() != Serial)
		{
			Serial = Model.GetSerial();
			Seen.Add(MurimResidentMoves::NameOf(Model.GetClip()));
		}
	}
	return FString::Join(Seen, TEXT(" "));
}
} // namespace MurimResidentMoveTest

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimMoveOrderTest, "MurimCore.Residents.T_CORE_51_Order",
                                 MurimResidentMoveTest::Flags)
bool FMurimMoveOrderTest::RunTest(const FString&)
{
	using namespace MurimResidentMoveTest;
	FMurimResidentMoveModel Model;
	Model.Configure(AllMoves());
	const auto Asks = [&](EMove Goal, const TCHAR* Way)
	{
		TestTrue(FString::Printf(TEXT("T-CORE-51 %s is accepted"), MurimResidentMoves::NameOf(Goal)), Model.Ask(Goal));
		TestEqual(FString::Printf(TEXT("T-CORE-51 the way to %s"), MurimResidentMoves::NameOf(Goal)), Follow(Model),
		          Way);
	};
	Asks(EMove::Sit, TEXT("SitDown Sit"));
	Asks(EMove::Eat, TEXT("StandUp TakeOff SitDownBare Eat"));
	Asks(EMove::Sleep, TEXT("LieDown Sleep"));
	Asks(EMove::Walk, TEXT("GetUp StandUpBare PutOn Walk"));
	Asks(EMove::Loaded, TEXT("TakeOff PickUp Loaded"));
	TestTrue(TEXT("T-CORE-51 both arms are full"), Model.HoldsBundle() && !Model.Ask(EMove::Salute) &&
	                                                   !Model.Ask(EMove::DoorPush) && !Model.Ask(EMove::GestureOut));
	Asks(EMove::Idle, TEXT("PickUp"));
	TestTrue(TEXT("T-CORE-51 stands with the bundle and may leave"), Model.IsHolding() && Model.CanLeave());
	Asks(EMove::Sweep, TEXT("PutDown Sweep"));
	TestTrue(TEXT("T-CORE-51 leaving things behind"), Model.Ask(EMove::Walk, EMurimResidentThings::Leave));
	TestEqual(TEXT("T-CORE-51 walks without them"), Follow(Model), FString(TEXT("WalkBare")));
	Asks(EMove::Idle, TEXT("Rest"));
	for (const bool bOwnClip : {true, false})
	{
		// An older set of clips has no frail or snow walk with free hands.
		FMurimResidentMoveLengths Lengths = AllMoves();
		Lengths.Sec[static_cast<int32>(EMove::FrailBare)] = bOwnClip ? 1.0 : 0.0;
		Lengths.Sec[static_cast<int32>(EMove::SnowBare)] = bOwnClip ? 1.0 : 0.0;
		FMurimResidentMoveModel Free;
		Free.Configure(Lengths);
		Free.Ask(EMove::TakeOff);
		Follow(Free);
		TestTrue(TEXT("T-CORE-51 frail with free hands"), Free.Ask(EMove::Frail, EMurimResidentThings::Leave));
		TestEqual(TEXT("T-CORE-51 stoops, or walks as usual"), Follow(Free),
		          FString(bOwnClip ? TEXT("FrailBare") : TEXT("WalkBare")));
		TestTrue(TEXT("T-CORE-51 through snow with free hands"), Free.Ask(EMove::Snow, EMurimResidentThings::Leave));
		TestEqual(TEXT("T-CORE-51 with high knees, or as usual"), Follow(Free),
		          FString(bOwnClip ? TEXT("SnowBare") : TEXT("WalkBare")));
	}
	Asks(EMove::PutOn, TEXT("PutOn Idle"));

	TestTrue(TEXT("T-CORE-51 a salute"), Model.Ask(EMove::Salute));
	TestTrue(TEXT("T-CORE-51 walking cuts it"), Model.Ask(EMove::Walk) && Model.GetMove() == EMove::Walk);
	TestTrue(TEXT("T-CORE-51 stumbles out of a walk"), Model.Stumble(EMove::StumbleL) && !Model.CanLeave());
	TestEqual(TEXT("T-CORE-51 and stands again"), Follow(Model), FString(TEXT("StumbleL Idle")));
	TestFalse(TEXT("T-CORE-51 a salute is no stumble"), Model.Stumble(EMove::Salute));
	Model.Ask(EMove::Sit);
	Follow(Model);
	TestFalse(TEXT("T-CORE-51 nobody stumbles on a seat"), Model.Stumble(EMove::StumbleF));
	const int32 Serial = Model.GetSerial();
	TestTrue(TEXT("T-CORE-51 asking again changes nothing"), Model.Ask(EMove::Sit) && Model.GetSerial() == Serial);

	Model.Reset();
	TestTrue(TEXT("T-CORE-51 ready to walk, not to carry"),
	         Model.IsReadyFor(EMove::Walk) && !Model.IsReadyFor(EMove::Loaded) && Model.CanAsk(EMove::Loaded));
	Asks(EMove::TakeOff, TEXT("TakeOff Rest"));
	TestFalse(TEXT("T-CORE-51 no work without the tools"), Model.Ask(EMove::Work, EMurimResidentThings::OutOfReach));
	TestTrue(TEXT("T-CORE-51 but a walk"), Model.CanAsk(EMove::Walk, EMurimResidentThings::OutOfReach));
	Asks(EMove::Work, TEXT("PutOn Work"));
	Asks(EMove::Sweep, TEXT("TakeOff Sweep"));
	Asks(EMove::Salute, TEXT("PutOn Salute Idle"));

	for (const EMove Busy : {EMove::TakeOff, EMove::PickUp})
	{
		Model.Reset();
		Model.Ask(Busy);
		Model.Step(0.1);
		TestTrue(TEXT("T-CORE-51 nobody stumbles with a thing half set down"),
		         Model.HoldsStill() && !Model.Stumble(EMove::StumbleF) && Model.IsBusy());
	}
	Follow(Model);
	TestTrue(TEXT("T-CORE-51 nor with the bundle in the arms"),
	         Model.IsHolding() && !Model.HoldsStill() && !Model.Stumble(EMove::StumbleF) && Model.IsHolding());

	// One clip less, and whatever leads through it or could not be undone is refused before anything changes.
	const TPair<EMove, EMove> Gaps[] = {{EMove::SitDown, EMove::Sit},   {EMove::StandUp, EMove::Sit},
	                                    {EMove::LieDown, EMove::Sleep}, {EMove::GetUp, EMove::Sleep},
	                                    {EMove::TakeOff, EMove::Sweep}, {EMove::PutOn, EMove::TakeOff},
	                                    {EMove::PickUp, EMove::Loaded}, {EMove::PutDown, EMove::PickUp}};
	for (const auto& Gap : Gaps)
	{
		FMurimResidentMoveLengths Lacks = AllMoves();
		Lacks.Sec[static_cast<int32>(Gap.Key)] = 0.0;
		Model.Configure(Lacks);
		const int32 Was = Model.GetSerial();
		TestTrue(FString::Printf(TEXT("T-CORE-51 without %s no %s"), MurimResidentMoves::NameOf(Gap.Key),
		                         MurimResidentMoves::NameOf(Gap.Value)),
		         !Model.Ask(Gap.Value) && Model.GetSerial() == Was && !Model.HasThingsOff() && !Model.HoldsBundle() &&
		             Model.GetPosture() == EMurimResidentPosture::Standing && Model.Ask(EMove::Walk));
	}

	FMurimResidentMoveLengths Doze = AllMoves();
	Doze.bDoze = true;
	Model.Configure(Doze);
	Asks(EMove::Sleep, TEXT("TakeOff LieDown Sleep"));
	Asks(EMove::Idle, TEXT("GetUp Rest"));

	Model.Configure(FMurimResidentMoveLengths{});
	TestFalse(TEXT("T-CORE-51 no clip, no move"), Model.Ask(EMove::Sit) || Model.Ask(EMove::Walk));
	TestTrue(TEXT("T-CORE-51 the stance needs none"), Model.Ask(EMove::Idle) && Model.GetClip() == EMove::Idle);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimMoveRulesTest, "MurimCore.Residents.T_CORE_52_Rules",
                                 MurimResidentMoveTest::Flags)
bool FMurimMoveRulesTest::RunTest(const FString&)
{
	using namespace MurimResidentMoveTest;
	const auto Gait = []()
	{
		FMurimResidentClipSpec Clip;
		Clip.Move = EMove::Walk;
		Clip.Frames = 34;
		Clip.bLoop = true;
		Clip.CycleCm = 76.0;
		Clip.Plant[0].Add({0.0, 0.6});
		Clip.Plant[1].Add({0.5, 1.1});
		return Clip;
	};
	const auto Keeps = [&](TFunctionRef<void(FMurimResidentMoves&)> Break)
	{
		FMurimResidentMovesConfig Config;
		FMurimResidentMoves& Person = Config.People.AddDefaulted_GetRef();
		Person.Id = 3;
		Person.Clips.Add(Gait());
		Break(Person);
		const FMurimConfigValidationResult Checked = MurimResidentMoves::Validate(Config);
		const int32 Kept = Config.People.IsEmpty() ? -1 : Config.People[0].Clips.Num();
		TestTrue(TEXT("T-CORE-52 whatever is left out is named"), (Kept == 1) == Checked.Warnings.IsEmpty());
		return Kept;
	};
	const double Bad = std::numeric_limits<double>::quiet_NaN();
	TestEqual(TEXT("T-CORE-52 a good row"), Keeps([](FMurimResidentMoves&) {}), 1);
	TestEqual(TEXT("T-CORE-52 no such person"), Keeps([](FMurimResidentMoves& P) { P.Id = 25; }), -1);
	TestEqual(TEXT("T-CORE-52 seat"), Keeps([Bad](FMurimResidentMoves& P) { P.SeatBackCm = Bad; }), -1);
	TestEqual(TEXT("T-CORE-52 feet"), Keeps([](FMurimResidentMoves& P) { P.FeetCm[1] = 99.0; }), -1);
	TestEqual(TEXT("T-CORE-52 bed"), Keeps([](FMurimResidentMoves& P) { P.BedAheadCm = 20.0; }), -1);
	TestEqual(TEXT("T-CORE-52 frames"), Keeps([](FMurimResidentMoves& P) { P.Clips[0].Frames = 0; }), 0);
	TestEqual(TEXT("T-CORE-52 stride"), Keeps([Bad](FMurimResidentMoves& P) { P.Clips[0].CycleCm = Bad; }), 0);
	TestEqual(TEXT("T-CORE-52 plant"), Keeps([](FMurimResidentMoves& P) { P.Clips[0].Plant[0][0].To01 = -1.0; }), 0);
	TestEqual(TEXT("T-CORE-52 a gait that never lifts a foot"),
	          Keeps([](FMurimResidentMoves& P) { P.Clips[0].Plant[1][0].To01 = 1.5; }), 0);
	TestEqual(TEXT("T-CORE-52 aside"), Keeps([](FMurimResidentMoves& P) { P.Clips[0].Aside.To01 = 1.5; }), 0);
	{
		FMurimResidentMovesConfig Twice;
		Twice.People.AddDefaulted_GetRef().Id = 3;
		Twice.People[0].Clips = {Gait(), Gait()};
		TestTrue(TEXT("T-CORE-52 the same move twice counts once"),
		         MurimResidentMoves::Validate(Twice).Warnings.Num() == 1 && Twice.People[0].Clips.Num() == 1);
	}
	for (int32 Index = 0; Index < static_cast<int32>(EMove::Count); ++Index)
	{
		EMove Read = EMove::Count;
		const EMove Move = static_cast<EMove>(Index);
		TestTrue(TEXT("T-CORE-52 names read back"),
		         MurimResidentMoves::Parse(MurimResidentMoves::NameOf(Move), Read) && Read == Move);
	}
	return !HasAnyErrors();
}

#endif

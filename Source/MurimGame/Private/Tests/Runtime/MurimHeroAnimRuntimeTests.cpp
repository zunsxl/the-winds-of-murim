#include "Components/SkeletalMeshComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Hero/MurimHeroAnimClips.h"
#include "Hero/MurimHeroAnimCore.h"
#include "Hero/MurimHeroAnimInstance.h"
#include "Hero/MurimHeroHair.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "MurimHeroLocomotionModel.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

namespace
{
constexpr EAutomationTestFlags GMurimHeroAnimTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr double GTimeSteps[] = {1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0};
constexpr double GMaxDriftCm = 3.0;
constexpr double GMaxJointDegPerSec = 3300.0; // Half as much again as the fastest joint in the clips themselves

// --- A skeleton with her joint positions and awkward bone axes ------------------------------------------------------

struct FJointRow
{
	const TCHAR* Name;
	const TCHAR* Parent;
	double Ahead;
	double Right;
	double Up;
};

const FJointRow GJoints[] = {
    {TEXT("root"), nullptr, 0.0, 0.0, 0.0},
    {TEXT("pelvis"), TEXT("root"), 1.6, 0.0, 87.0},
    {TEXT("spine_01"), TEXT("pelvis"), 2.3, 0.0, 96.1},
    {TEXT("spine_02"), TEXT("spine_01"), 2.3, 0.0, 100.0},
    {TEXT("spine_03"), TEXT("spine_02"), 2.3, 0.0, 104.0},
    {TEXT("spine_04"), TEXT("spine_03"), 2.2, 0.0, 107.4},
    {TEXT("spine_05"), TEXT("spine_04"), 1.9, 0.0, 115.2},
    {TEXT("upperarm_l"), TEXT("spine_05"), 0.3, -14.0, 128.5},
    {TEXT("lowerarm_l"), TEXT("upperarm_l"), 0.1, -20.7, 103.9},
    {TEXT("upperarm_r"), TEXT("spine_05"), -1.3, 13.5, 128.2},
    {TEXT("lowerarm_r"), TEXT("upperarm_r"), -4.7, 19.4, 103.7},
    {TEXT("neck_01"), TEXT("spine_05"), -1.0, 0.0, 135.6},
    {TEXT("neck_02"), TEXT("neck_01"), 0.8, 0.0, 140.3},
    {TEXT("head"), TEXT("neck_02"), 2.4, 0.0, 144.7},
    {TEXT("hair_back_01"), TEXT("head"), -8.0, 0.0, 150.0},
    {TEXT("hair_back_02"), TEXT("hair_back_01"), -9.5, 0.0, 142.0},
    {TEXT("hair_back_03"), TEXT("hair_back_02"), -10.5, 0.0, 134.0},
    {TEXT("hair_back_04"), TEXT("hair_back_03"), -11.0, 0.0, 126.0},
    {TEXT("hair_back_05"), TEXT("hair_back_04"), -11.0, 0.0, 118.0},
    {TEXT("hair_side_01"), TEXT("head"), 8.0, -8.0, 152.0},
    {TEXT("hair_side_02"), TEXT("hair_side_01"), 8.5, -9.0, 145.0},
    {TEXT("hair_side_03"), TEXT("hair_side_02"), 8.5, -9.5, 138.0},
    {TEXT("thigh_l"), TEXT("pelvis"), 1.0, -10.2, 85.0},
    {TEXT("calf_l"), TEXT("thigh_l"), 1.0, -8.9, 46.3},
    {TEXT("calf_twist_01_l"), TEXT("calf_l"), -0.8, -9.3, 21.8},
    {TEXT("foot_l"), TEXT("calf_l"), -1.6, -9.5, 9.5},
    {TEXT("ball_l"), TEXT("foot_l"), 8.9, -10.8, 3.0},
    {TEXT("thigh_r"), TEXT("pelvis"), 1.0, 9.5, 85.0},
    {TEXT("calf_r"), TEXT("thigh_r"), 1.0, 8.2, 46.3},
    {TEXT("calf_twist_01_r"), TEXT("calf_r"), -0.8, 8.6, 21.8},
    {TEXT("foot_r"), TEXT("calf_r"), -1.6, 8.9, 9.5},
    {TEXT("ball_r"), TEXT("foot_r"), 8.9, 10.2, 3.0},
};

/** Faces this way in component space, as an imported mesh may. */
FMurimHeroRig MakeRig(double ForwardYawDeg)
{
	TArray<FName> Names;
	TArray<int32> Parents;
	TArray<FTransform> Component;
	TArray<FTransform> Local;
	for (const FJointRow& Row : GJoints)
	{
		const int32 Bone = Names.Num();
		Names.Add(Row.Name);
		Parents.Add(Row.Parent ? Names.IndexOfByKey(FName(Row.Parent)) : INDEX_NONE);
		const FRotator Axes = Bone == 0 ? FRotator::ZeroRotator : FRotator(Bone * 37.0, Bone * 71.0, Bone * 13.0);
		Component.Add(FTransform(
		    Axes, MurimHeroMath::YawQuat(ForwardYawDeg).RotateVector(FVector(Row.Ahead, Row.Right, Row.Up))));
		Local.Add(Bone == 0 ? Component[0] : Component[Bone].GetRelativeTransform(Component[Parents[Bone]]));
	}
	FMurimHeroRig Rig;
	Rig.Build(Names, Parents, Local);
	return Rig;
}

// --- Clips built in code --------------------------------------------------------------------------------------------

struct FCodeLoop
{
	EMurimHeroClip Clip;
	double Speed;
	double StepsPerSec;
	double Ground; // Share of the stride a foot is down
	double ArcCm;
	double LeanDeg;
};

const FCodeLoop GLoops[] = {
    {EMurimHeroClip::Walk, 140.0, 1.9, 0.60, 8.0, 2.0},
    {EMurimHeroClip::Jog, 380.0, 3.0, 0.32, 18.0, 9.0},
    {EMurimHeroClip::Sprint, 590.0, 3.75, 0.24, 30.0, 20.0},
};

/** A skeleton and its clips, from code or from the imported assets. */
class IHeroKit
{
public:
	virtual ~IHeroKit() = default;
	virtual const FMurimHeroRig& GetRig() const = 0;
	virtual void Fill(FMurimHeroClipSet& Out) const = 0;
	virtual void Sample(EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal) const = 0;
};

/** Poses for the code-built clips: feet on a path, legs solved, arms and chest moving a little. */
class FCodeKit final : public IHeroKit
{
public:
	explicit FCodeKit(double ForwardYawDeg) : Rig(MakeRig(ForwardYawDeg)) {}
	virtual const FMurimHeroRig& GetRig() const override
	{
		return Rig;
	}

	virtual void Fill(FMurimHeroClipSet& Out) const override
	{
		for (const FCodeLoop& Loop : GLoops)
		{
			FMurimHeroClipFact& Fact = Out.Facts[static_cast<int32>(Loop.Clip)];
			Fact.bLoop = true;
			Fact.DurationSec = 2.0 / Loop.StepsPerSec;
			Fact.SpeedCmPerSec = Loop.Speed;
			Fact.StrideCm = Loop.Speed * Fact.DurationSec;
			Fact.Planted[0].Add(FMurimHeroWindow{0.0, Loop.Ground});
			Fact.Planted[1].Add(FMurimHeroWindow{0.5, 0.5 + Loop.Ground});
			Out.bLoaded[static_cast<int32>(Loop.Clip)] = true;
		}
		const TPair<EMurimHeroClip, double> Others[] = {{EMurimHeroClip::Idle, 6.0},
		                                                {EMurimHeroClip::JumpRise, 0.33},
		                                                {EMurimHeroClip::Fall, 0.6},
		                                                {EMurimHeroClip::Land, 0.4}};
		for (const TPair<EMurimHeroClip, double>& Other : Others)
		{
			FMurimHeroClipFact& Fact = Out.Facts[static_cast<int32>(Other.Key)];
			Fact.DurationSec = Other.Value;
			Fact.bLoop = Other.Key == EMurimHeroClip::Idle || Other.Key == EMurimHeroClip::Fall;
			Out.bLoaded[static_cast<int32>(Other.Key)] = true;
		}
	}

	virtual void Sample(EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal) const override
	{
		FMurimHeroPrint Prints[2];
		double PelvisDrop = 0.5 + 0.3 * FMath::Sin(2.0 * UE_DOUBLE_PI * Time01);
		double Lean = 1.0;
		double ArmDeg = 0.0;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			Prints[Side].BallCm = FVector(8.9, Side == 0 ? -10.8 : 10.2, 0.0);
		}
		for (const FCodeLoop& Loop : GLoops)
		{
			if (Loop.Clip == Clip)
			{
				const double Stride = Loop.Speed * 2.0 / Loop.StepsPerSec;
				const double Half = 0.5 * Loop.Ground * Stride;
				Prints[0] = LoopPrint(Loop, Time01, -10.0);
				Prints[1] = LoopPrint(Loop, Time01 + 0.5, 10.0);
				PelvisDrop = 77.0 - FMath::Sqrt(FMath::Max(100.0, 77.0 * 77.0 - Half * Half)) + 1.0;
				PelvisDrop = FMath::Min(PelvisDrop, 14.0);
				Lean = Loop.LeanDeg;
				ArmDeg = Loop.LeanDeg * 2.0 * FMath::Sin(2.0 * UE_DOUBLE_PI * Time01);
			}
		}
		if (Clip == EMurimHeroClip::JumpRise || Clip == EMurimHeroClip::Fall)
		{
			Prints[0].BallCm += FVector(14.0, 0.0, 16.0);
			Prints[1].BallCm += FVector(-16.0, 0.0, 9.0);
			Prints[0].PitchDeg = Prints[1].PitchDeg = -25.0;
		}
		if (Clip == EMurimHeroClip::Land)
		{
			PelvisDrop = 10.0 * FMath::Sin(UE_DOUBLE_PI * FMath::Min(1.0, Time01 * 1.2)) + 0.5;
		}
		Bake(Prints, PelvisDrop, Lean, ArmDeg, OutLocal);
	}

private:
	static FMurimHeroPrint LoopPrint(const FCodeLoop& Loop, double Phase, double RightCm)
	{
		const double Stride = Loop.Speed * 2.0 / Loop.StepsPerSec;
		const double Front = 0.5 * Loop.Ground * Stride;
		const double P = FMath::Frac(Phase);
		FMurimHeroPrint Print;
		Print.BallCm = FVector(Front - P * Stride, RightCm, 0.0);
		if (P > Loop.Ground)
		{
			const double Alpha = (P - Loop.Ground) / (1.0 - Loop.Ground);
			Print.BallCm.X = FMath::Lerp(-Front, Front, MurimHeroMath::Ease(Alpha));
			Print.BallCm.Z = Loop.ArcCm * FMath::Sin(UE_DOUBLE_PI * Alpha);
			Print.PitchDeg = -30.0 * FMath::Sin(UE_DOUBLE_PI * Alpha);
		}
		return Print;
	}

	void Bake(FMurimHeroPrint (&Prints)[2], double PelvisDrop, double LeanDeg, double ArmDeg,
	          TArray<FTransform>& OutLocal) const
	{
		const FQuat Face = MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
		const FVector Side = Face.GetRightVector();
		TArray<FTransform> Component;
		OutLocal = Rig.RefLocal;
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			Component.Add(Bone == 0 ? OutLocal[0] : OutLocal[Bone] * Component[Rig.Parents[Bone]]);
			const FString Name = Rig.Names[Bone].ToString();
			const double Pitch = Name == TEXT("spine_01")     ? LeanDeg
			                     : Name == TEXT("upperarm_l") ? -ArmDeg
			                     : Name == TEXT("upperarm_r") ? ArmDeg
			                                                  : 0.0;
			if (Bone == Rig.Pelvis)
			{
				Component[Bone].AddToTranslation(FVector(0.0, 0.0, -PelvisDrop));
			}
			Component[Bone].SetRotation(FQuat(Side, FMath::DegreesToRadians(Pitch)) * Component[Bone].GetRotation());
		}
		for (int32 Leg = 0; Leg < 2; ++Leg)
		{
			Prints[Leg].BallCm = Face.RotateVector(Prints[Leg].BallCm);
			Prints[Leg].YawDeg += Rig.ForwardYawDeg;
			FMurimHeroLegSolve::LeanToReach(Rig.Legs[Leg], Component[Rig.Legs[Leg].Thigh].GetLocation(),
			                                FVector::UpVector, 75.0, Prints[Leg]);
			FMurimHeroLegSolve::Apply(Rig, Rig.Legs[Leg], Rig.Legs[Leg].FootOf(Prints[Leg], FVector::UpVector),
			                          OutLocal, Component);
		}
		for (int32 Bone = 1; Bone < Rig.Num(); ++Bone)
		{
			OutLocal[Bone] = Component[Bone].GetRelativeTransform(Component[Rig.Parents[Bone]]);
		}
	}

	FMurimHeroRig Rig;
};

/** The clips every bench uses unless a test brings its own. */
const IHeroKit* GHeroKit = nullptr;

const IHeroKit& HeroKit()
{
	static const FCodeKit Code(90.0);
	return GHeroKit ? *GHeroKit : static_cast<const IHeroKit&>(Code);
}

// --- Floors ---------------------------------------------------------------------------------------------------------

/** Level ground, then a ramp or a flight along +X from the origin, then level ground again. */
class FCodeFloor final : public IMurimHeroFloor
{
public:
	double SlopeRise = 0.0; // Rise per centimetre for a ramp
	double TreadCm = 0.0;   // Above zero for steps
	double RiseCm = 0.0;
	double LengthCm = 1.0e6;
	bool bNothing = false;

	double HeightAt(double X) const
	{
		const double Along = FMath::Clamp(X, 0.0, LengthCm);
		return TreadCm > 0.0 ? (X < 0.0 ? 0.0 : (FMath::FloorToDouble(Along / TreadCm) + 1.0) * RiseCm)
		                     : Along * SlopeRise;
	}
	/** The line a body follows: the slope itself, or the middle of the steps. */
	double BodyHeightAt(double X) const
	{
		return TreadCm > 0.0 ? FMath::Clamp(X + 0.5 * TreadCm, 0.0, LengthCm) / TreadCm * RiseCm : HeightAt(X);
	}
	virtual bool FindTop(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm,
	                     FVector& OutNormal) const override
	{
		const double Top = HeightAt(AtCm.X);
		OutCm = FVector(AtCm.X, AtCm.Y, Top);
		const bool bSlope = TreadCm <= 0.0 && AtCm.X > 0.0 && AtCm.X < LengthCm;
		OutNormal = bSlope ? FVector(-SlopeRise, 0.0, 1.0).GetSafeNormal() : FVector::UpVector;
		return !bNothing && Top <= AtCm.Z + UpCm && Top >= AtCm.Z - DownCm;
	}
	virtual double ClearLength(const FVector& FromCm, const FVector& ToCm) const override
	{
		const double Far = FVector::Dist(FromCm, ToCm);
		for (double At = 0.0; At < Far; At += 0.1)
		{
			if (HeightAt(FMath::Lerp(FromCm.X, ToCm.X, At / Far)) > FromCm.Z)
			{
				return At;
			}
		}
		return Far;
	}
};

// --- The hero in a box ----------------------------------------------------------------------------------------------

struct FFootLog
{
	FVector AnchorCm = FVector::ZeroVector;
	bool bWas = false;
	double WorstDriftCm = 0.0;
	double WorstToeInCm = 0.0;
	int32 Strikes = 0;
	int32 PlantedFrames = 0;
};

class FHeroBench
{
public:
	explicit FHeroBench(bool bWithClips = true) : Kit(HeroKit()), Rig(Kit.GetRig()), Model(Config)
	{
		if (bWithClips)
		{
			Kit.Fill(Core.Clips);
		}
		Core.Prepare(Rig,
		             [this](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { Kit.Sample(Clip, At, Out); });
		Model.Reset(0.0);
	}

	void Step(double Dt)
	{
		FMurimHeroGround Ground;
		Ground.bGrounded = Height <= 1.0e-6;
		const bool bUp = FMath::Cos(FMath::DegreesToRadians(Model.GetMotion().FacingYawDeg)) >= 0.0;
		Ground.bStairs = Floor.TreadCm > 0.0 && Root.X > -10.0 && Root.X < Floor.LengthCm;
		Ground.TreadDepthCm = Floor.TreadCm;
		Ground.RiseCm = bUp ? Floor.RiseCm : -Floor.RiseCm;
		const FMurimHeroMotion& Motion = Model.Step(Dt, Intent, Ground);
		Intent.bJumpPressed = false;
		Root.X += Motion.VelocityCmPerSec.X * Dt;
		Root.Y += Motion.VelocityCmPerSec.Y * Dt;
		Height = Motion.bGrounded ? 0.0 : FMath::Max(0.0, Height + Motion.VerticalCmPerSec * Dt);
		Root.Z = Floor.BodyHeightAt(Root.X) + Height;
		Model.CommitResolved(Motion.VelocityCmPerSec, Motion.VerticalCmPerSec, Dt);
		Pose(Model.GetMotion(), Dt);
	}

	void Pose(const FMurimHeroMotion& Motion, double Dt)
	{
		FMurimHeroFrame Frame;
		Frame.Motion = Motion;
		// The mesh component turns with the legs and makes her imported forward axis point along them.
		Frame.ComponentToWorld = FTransform(MurimHeroMath::YawQuat(Motion.FacingYawDeg - Rig.ForwardYawDeg), Root);
		Frame.WindCmPerSec2 = Wind;
		Frame.Dt = Dt;
		Core.Update(Frame, Floor);
		const TArray<FTransform> Before = Core.GetPoser().GetLocal();
		Core.Evaluate([this](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { Kit.Sample(Clip, At, Out); });
		Measure(Before, Dt);
	}

	void Run(double Seconds, double Dt)
	{
		const int32 Count = FMath::RoundToInt32(Seconds / Dt);
		for (int32 Frame = 0; Frame < Count; ++Frame)
		{
			Step(Dt);
		}
	}

	void Go(double YawDeg, bool bSprint, bool bWalk)
	{
		const FVector Way = MurimHeroMath::YawQuat(YawDeg).GetForwardVector();
		Intent.MoveDir = FMurimVec2{Way.X, Way.Y};
		Intent.bSprint = bSprint;
		Intent.bWalk = bWalk;
	}
	void Halt()
	{
		Intent.MoveDir = FMurimVec2{};
	}

	void ClearLog()
	{
		Feet[0] = Feet[1] = FFootLog{};
		WorstTurnDegPerSec = 0.0;
		WorstStretchCm = 0.0;
		WorstKneeBackCm = 0.0;
		Frames = 0;
		History.Reset();
	}

	double Drift() const
	{
		return FMath::Max(Feet[0].WorstDriftCm, Feet[1].WorstDriftCm);
	}
	double ToeIn() const
	{
		return FMath::Max(Feet[0].WorstToeInCm, Feet[1].WorstToeInCm);
	}
	double PlantedShare() const
	{
		return Frames > 0 ? 0.5 * (Feet[0].PlantedFrames + Feet[1].PlantedFrames) / Frames : 0.0;
	}

	FMurimHeroMovementConfig Config;
	const IHeroKit& Kit;
	const FMurimHeroRig& Rig;
	FCodeFloor Floor;
	FMurimHeroAnimCore Core;
	FMurimHeroLocomotionModel Model;
	FMurimHeroIntent Intent;
	FVector Root = FVector::ZeroVector;
	FVector Wind = FVector::ZeroVector;
	double Height = 0.0;
	FFootLog Feet[2];
	double WorstTurnDegPerSec = 0.0;
	FName WorstBone;
	double WorstStretchCm = 0.0;
	double WorstKneeBackCm = 0.0;
	int32 Frames = 0;
	int32 Posed = 0; // The first pose has nothing to be compared with
	TArray<TArray<FTransform>> History;

private:
	void Measure(const TArray<FTransform>& Before, double Dt)
	{
		++Frames;
		const FMurimHeroPoseResult& Result = Core.GetResult();
		const TArray<FTransform>& Component = Core.GetPoser().GetComponent();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FFootLog& Log = Feet[Side];
			const FVector Ball = Result.Prints[Side].BallCm;
			if (Result.bPlanted[Side])
			{
				Log.AnchorCm = Log.bWas ? Log.AnchorCm : Ball;
				Log.Strikes += Log.bWas ? 0 : 1;
				Log.WorstDriftCm = FMath::Max(Log.WorstDriftCm, FVector::Dist(Ball, Log.AnchorCm));
				++Log.PlantedFrames;
				const FVector Toe = Ball + MurimHeroMath::YawQuat(Result.Prints[Side].YawDeg).GetForwardVector() *
				                               FMurimHeroRig::ToeAheadCm;
				Log.WorstToeInCm =
				    FMath::Max(Log.WorstToeInCm, Floor.TreadCm > 0.0 ? Floor.HeightAt(Toe.X) - Toe.Z : 0.0);
			}
			Log.bWas = Result.bPlanted[Side];
			MeasureLeg(Rig.Legs[Side], Component);
		}
		if (Dt > 0.0)
		{
			MeasureTurns(Before, Dt);
		}
		++Posed;
	}

	/** The furthest any joint turns in a thirtieth of a second, so that the limit means the same at every frame rate.
	 */
	void MeasureTurns(const TArray<FTransform>& Before, double Dt)
	{
		const int32 Span = FMath::Max(1, FMath::RoundToInt32(1.0 / (30.0 * Dt)));
		History.Add(Before);
		if (History.Num() > Span)
		{
			History.RemoveAt(0, History.Num() - Span, EAllowShrinking::No);
		}
		for (int32 Bone = 1; Bone < Rig.Num() && Posed >= History.Num();
		     ++Bone) // The root only makes up for the component
		{
			const double Turn = FMath::RadiansToDegrees(
			    History[0][Bone].GetRotation().AngularDistance(Core.GetPoser().GetLocal()[Bone].GetRotation()));
			const double Speed = Turn / (History.Num() * Dt);
			if (Speed > WorstTurnDegPerSec &&
			    !Rig.Names[Bone].ToString().StartsWith(TEXT("hair_"))) // See the hair test
			{
				WorstTurnDegPerSec = Speed;
				WorstBone = Rig.Names[Bone];
			}
		}
	}

	void MeasureLeg(const FMurimHeroLeg& Leg, const TArray<FTransform>& Component)
	{
		const FVector Hip = Component[Leg.Thigh].GetLocation();
		const FVector Knee = Component[Leg.Calf].GetLocation();
		const FVector Ankle = Component[Leg.Foot].GetLocation();
		const double Stretch = FMath::Max(FMath::Abs(FVector::Dist(Hip, Knee) - Leg.ThighCm),
		                                  FMath::Abs(FVector::Dist(Knee, Ankle) - Leg.CalfCm));
		WorstStretchCm = FMath::Max(WorstStretchCm, Stretch);
		// Judged from the hips, not from the solver's own hinge: the knee bends to the front of the leg.
		const FVector Across = Component[Rig.Legs[1].Thigh].GetLocation() - Component[Rig.Legs[0].Thigh].GetLocation();
		const FVector Line = (Ankle - Hip).GetSafeNormal();
		const FVector Off = (Knee - Hip) - Line * FVector::DotProduct(Knee - Hip, Line);
		if (Off.Size() > 1.0 && FVector::DotProduct(Off, FVector::CrossProduct(Line, Across)) < 0.0)
		{
			WorstKneeBackCm = FMath::Max(WorstKneeBackCm, Off.Size());
		}
	}
};

/** The same limits apply to every way of moving. */
void CheckContact(FAutomationTestBase& Test, const FHeroBench& Bench, const FString& What, double MinPlanted)
{
	Test.AddInfo(FString::Printf(TEXT("%s: drift %.2f cm, toe in %.2f cm, planted %.0f%%, strikes %d/%d, stretch %.3f "
	                                  "cm, fastest joint %.0f deg/s (%s)"),
	                             *What, Bench.Drift(), Bench.ToeIn(), Bench.PlantedShare() * 100.0,
	                             Bench.Feet[0].Strikes, Bench.Feet[1].Strikes, Bench.WorstStretchCm,
	                             Bench.WorstTurnDegPerSec, *Bench.WorstBone.ToString()));
	Test.TestTrue(What + TEXT(": a planted foot stays within 3 cm"), Bench.Drift() <= GMaxDriftCm);
	Test.TestTrue(What + TEXT(": the feet are planted often enough for the drift to mean something"),
	              Bench.PlantedShare() >= MinPlanted && Bench.Feet[0].Strikes > 0 && Bench.Feet[1].Strikes > 0);
	Test.TestTrue(What + TEXT(": toes stay out of risers"), Bench.ToeIn() < 1.0);
	Test.TestTrue(What + TEXT(": no leg stretches"), Bench.WorstStretchCm < 0.05);
	Test.TestTrue(What + TEXT(": no knee turns back"), Bench.WorstKneeBackCm <= 0.0);
	Test.TestTrue(What + TEXT(": no joint snaps"), Bench.WorstTurnDegPerSec < GMaxJointDegPerSec);
}

struct FGaitRow
{
	const TCHAR* Name;
	bool bSprint;
	bool bWalk;
	double StepsPerSec;
	double MinPlanted;
};

const FGaitRow GGaits[] = {{TEXT("Walk"), false, true, 1.9, 0.45},
                           {TEXT("Jog"), false, false, 3.0, 0.20},
                           {TEXT("Sprint"), true, false, 3.75, 0.12}};
} // namespace

/** T-ENG-47: loops are read at Stride01 and the feet land at the baseline's step rate at every time step. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimStrideTest, "Murim.Runtime.HeroAnim.Stride", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimStrideTest::RunTest(const FString&)
{
	for (const FGaitRow& Gait : GGaits)
	{
		for (const double Dt : GTimeSteps)
		{
			FHeroBench Bench;
			Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
			Bench.Run(2.0, Dt);
			Bench.ClearLog();
			Bench.Run(8.0, Dt);
			const double Rate = (Bench.Feet[0].Strikes + Bench.Feet[1].Strikes) / 8.0;
			const FString What = FString::Printf(TEXT("%s at %.0f fps"), Gait.Name, 1.0 / Dt);
			AddInfo(FString::Printf(TEXT("%s: %.3f steps/s"), *What, Rate));
			// Eight seconds hold a whole number of steps only by luck, so one step either way is counting error.
			TestTrue(What + TEXT(": step rate within 5%"),
			         FMath::Abs(Rate - Gait.StepsPerSec) <= Gait.StepsPerSec * 0.05 + 0.5 / 8.0);
			const FMurimHeroScore& Score = Bench.Core.GetInput().Score;
			for (int32 Index = 0; Index < Score.SampleCount; ++Index)
			{
				// After a start led by the other foot the clips run exactly half a stride from the model.
				const double Off = FMath::Frac(Score.Samples[Index].Time01 - Bench.Model.GetMotion().Stride01 + 0.25);
				TestEqual(What + TEXT(": the loop is read at the stride"), FMath::Fmod(Off, 0.5), 0.25, 1.0e-6);
			}
		}
	}
	return true;
}

/** T-ENG-48: planted feet hold still on flat ground, ramps and steps, up and down, at every gait and time step. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimFootLockTest, "Murim.Runtime.HeroAnim.FootLock", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimFootLockTest::RunTest(const FString&)
{
	struct FGroundRow
	{
		const TCHAR* Name;
		double SlopeRise;
		double TreadCm;
		double RiseCm;
	};
	const FGroundRow Grounds[] = {{TEXT("flat"), 0.0, 0.0, 0.0},
	                              {TEXT("12 degree ramp"), 0.2126, 0.0, 0.0},
	                              {TEXT("22 degree ramp"), 0.4040, 0.0, 0.0},
	                              {TEXT("public flight"), 0.0, 29.5, 17.9},
	                              {TEXT("low steps"), 0.0, 38.0, 12.0}};
	for (const FGroundRow& Ground : Grounds)
	{
		for (const FGaitRow& Gait : GGaits)
		{
			for (const double Dt : GTimeSteps)
			{
				for (const bool bUp : {true, false})
				{
					FHeroBench Bench;
					Bench.Floor.SlopeRise = Ground.SlopeRise;
					Bench.Floor.TreadCm = Ground.TreadCm;
					Bench.Floor.RiseCm = Ground.RiseCm;
					Bench.Floor.LengthCm = 4000.0;
					Bench.Root.X = bUp ? -200.0 : 4200.0;
					Bench.Model.Reset(bUp ? 0.0 : 180.0);
					Bench.Go(bUp ? 0.0 : 180.0, Gait.bSprint, Gait.bWalk);
					Bench.Run(6.0, Dt);
					CheckContact(*this, Bench,
					             FString::Printf(TEXT("%s, %s %s at %.0f fps"), Gait.Name, Ground.Name,
					                             bUp ? TEXT("up") : TEXT("down"), 1.0 / Dt),
					             Gait.MinPlanted * 0.6);
				}
			}
		}
	}
	return true;
}

/** T-ENG-48: and through 90 and 180 degree turns, gait changes, starts and stops. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimTurnTest, "Murim.Runtime.HeroAnim.TurnsAndGaits",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimTurnTest::RunTest(const FString&)
{
	for (const double Dt : GTimeSteps)
	{
		for (const double Turn : {90.0, -90.0, 180.0})
		{
			for (const FGaitRow& Gait : GGaits)
			{
				FHeroBench Bench;
				double Yaw = 0.0;
				Bench.Go(Yaw, Gait.bSprint, Gait.bWalk);
				Bench.Run(1.3, Dt);
				for (int32 Leg = 0; Leg < 5; ++Leg)
				{
					Yaw += Turn;
					Bench.Go(Yaw, Gait.bSprint, Gait.bWalk);
					Bench.Run(1.17, Dt);
				}
				CheckContact(*this, Bench,
				             FString::Printf(TEXT("%s turning %.0f at %.0f fps"), Gait.Name, Turn, 1.0 / Dt),
				             Gait.MinPlanted * 0.6);
			}
		}
		FHeroBench Bench;
		for (int32 Round = 0; Round < 4; ++Round)
		{
			for (const int32 Next : {0, 1, 2, 0, 2, 1})
			{
				Bench.Go(0.0, GGaits[Next].bSprint, GGaits[Next].bWalk);
				Bench.Run(0.71 + 0.13 * Round, Dt);
			}
			Bench.Halt();
			Bench.Run(0.6, Dt);
		}
		CheckContact(*this, Bench, FString::Printf(TEXT("Gait changes and stops at %.0f fps"), 1.0 / Dt), 0.2);
	}
	return true;
}

/** T-ENG-49: anything can be cut short on the next frame. No joint snaps, and the change reads within two frames. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimInterruptTest, "Murim.Runtime.HeroAnim.Interrupts",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimInterruptTest::RunTest(const FString&)
{
	for (const double Dt : GTimeSteps)
	{
		FHeroBench Bench;
		FRandomStream Random(77);
		for (int32 Turn = 0; Turn < 160; ++Turn)
		{
			const int32 Pick = Random.RandRange(0, 7);
			const double Yaw = 45.0 * Random.RandRange(0, 7);
			if (Pick == 0)
			{
				Bench.Halt();
			}
			else if (Pick == 1)
			{
				Bench.Intent.bJumpPressed = true;
			}
			else
			{
				const FGaitRow& Gait = GGaits[Pick % 3];
				Bench.Go(Yaw, Gait.bSprint, Gait.bWalk);
			}
			Bench.Run(Random.FRandRange(0.04, 0.45), Dt);
		}
		const FString What = FString::Printf(TEXT("160 cuts at %.0f fps"), 1.0 / Dt);
		CheckContact(*this, Bench, What, 0.1);
	}

	struct FAnswerRow
	{
		const TCHAR* Name;
		bool bFromSprint;
		bool bJump;
	};
	for (const FAnswerRow& Row :
	     {FAnswerRow{TEXT("a start"), false, false}, FAnswerRow{TEXT("a stop"), true, false},
	      FAnswerRow{TEXT("a jump from a run"), true, true}, FAnswerRow{TEXT("a standing jump"), false, true}})
	{
		constexpr double Dt = 1.0 / 60.0;
		FHeroBench Changed;
		FHeroBench Same;
		for (FHeroBench* Bench : {&Changed, &Same})
		{
			if (Row.bFromSprint)
			{
				Bench->Go(0.0, true, false);
			}
			Bench->Run(2.0, Dt);
		}
		if (Row.bJump)
		{
			Changed.Intent.bJumpPressed = true;
		}
		else if (Row.bFromSprint)
		{
			Changed.Halt();
		}
		else
		{
			Changed.Go(0.0, true, false);
		}
		Changed.Run(2.0 * Dt, Dt);
		Same.Run(2.0 * Dt, Dt);
		double Moved = 0.0;
		for (int32 Bone = 0; Bone < Changed.Rig.Num(); ++Bone)
		{
			const FVector A = Changed.Core.GetPoser().GetComponent()[Bone].GetLocation() + Changed.Root;
			const FVector B = Same.Core.GetPoser().GetComponent()[Bone].GetLocation() + Same.Root;
			Moved = FMath::Max(Moved, FVector::Dist(A, B));
		}
		AddInfo(FString::Printf(TEXT("After two frames %s has moved a joint %.1f cm"), Row.Name, Moved));
		TestTrue(FString::Printf(TEXT("%s reads within two frames"), Row.Name), Moved >= 2.0);
	}
	return true;
}

/** T-ENG-50: a foot that cannot be reached is let go. The leg neither stretches nor folds back. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimReachTest, "Murim.Runtime.HeroAnim.OutOfReach", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimReachTest::RunTest(const FString&)
{
	constexpr double Dt = 1.0 / 60.0;
	FHeroBench Bench;
	Bench.Run(1.0, Dt);
	TestTrue(TEXT("Both feet stand at rest"), Bench.Core.GetResult().bPlanted[0] && Bench.Core.GetResult().bPlanted[1]);
	// The body is dragged sideways without the legs being told, faster than they can follow.
	FMurimHeroMotion Motion = Bench.Model.GetMotion();
	bool bReleased = false;
	for (int32 Frame = 0; Frame < 60; ++Frame)
	{
		Bench.Root.Y += 14.0;
		Bench.Pose(Motion, Dt);
		bReleased |= !Bench.Core.GetResult().bPlanted[0] || !Bench.Core.GetResult().bPlanted[1];
	}
	TestTrue(TEXT("A foot lets go"), bReleased);
	TestTrue(TEXT("No planted foot was dragged"), Bench.Drift() <= GMaxDriftCm);
	TestTrue(TEXT("No leg stretched"), Bench.WorstStretchCm < 0.05);
	TestTrue(TEXT("No knee turned back"), Bench.WorstKneeBackCm <= 0.0);
	for (int32 Frame = 0; Frame < 60; ++Frame)
	{
		Bench.Pose(Motion, Dt);
	}
	TestTrue(TEXT("Both feet stand again"), Bench.Core.GetResult().bPlanted[0] && Bench.Core.GetResult().bPlanted[1]);

	FMurimHeroPrint Far;
	Far.BallCm = FVector(300.0, 0.0, 0.0);
	TestFalse(
	    TEXT("A foothold three metres off is refused"),
	    FMurimHeroLegSolve::LeanToReach(Bench.Rig.Legs[0], FVector(0.0, 0.0, 85.0), FVector::UpVector, 75.0, Far));
	return true;
}

namespace
{
/**
 * How far the long back strand has swung from its combed line, beyond what the lean of her back forces on it.
 * Her head stays level while the trunk leans into a run, and hair cannot hang through her back.
 */
double SwingDeg(const FMurimHeroRig& Rig, const TArray<FTransform>& Now)
{
	const auto Line = [&Rig](const TArray<FTransform>& Pose, const TCHAR* From, const TCHAR* To)
	{ return (Pose[Rig.Find(To)].GetLocation() - Pose[Rig.Find(From)].GetLocation()).GetSafeNormal(); };
	const auto Between = [](const FVector& A, const FVector& B)
	{ return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(A, B), -1.0, 1.0))); };
	const TCHAR* const Top = TEXT("hair_back_01");
	const TCHAR* const Tip = TEXT("hair_back_05");
	const FQuat Head = Now[Rig.Head].GetRotation() * Rig.RefComponent[Rig.Head].GetRotation().Inverse();
	const double Swing = Between(Line(Now, Top, Tip), Head.RotateVector(Line(Rig.RefComponent, Top, Tip)));
	const double Lean = Between(Line(Now, TEXT("spine_03"), TEXT("neck_01")),
	                            Line(Rig.RefComponent, TEXT("spine_03"), TEXT("neck_01")));
	return Swing - Lean;
}
} // namespace

/** T-ENG-51: hair keeps its length, settles, does not enter the body and behaves alike at every time step. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHairTest, "Murim.Runtime.HeroAnim.Hair", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHairTest::RunTest(const FString&)
{
	TArray<double> Sway;
	for (const double Dt : GTimeSteps)
	{
		const FString At = FString::Printf(TEXT(" at %.0f fps"), 1.0 / Dt);
		FHeroBench Bench;
		const int32 Tip = Bench.Rig.Find(TEXT("hair_back_05"));
		const int32 Head = Bench.Rig.Head;
		const FVector Rest =
		    Bench.Rig.RefComponent[Tip].GetRelativeTransform(Bench.Rig.RefComponent[Head]).GetLocation();
		double WorstSway = 0.0;
		double WorstSwingDeg = 0.0;
		double WorstLength = 0.0;
		double WorstSpeed = 0.0;
		FVector Last = FVector::ZeroVector;
		TArray<FVector> Trail; // The last thirtieth of a second, as for the joints
		const int32 Span = FMath::Max(1, FMath::RoundToInt32(1.0 / (30.0 * Dt)));
		const auto Watch = [&](double Seconds)
		{
			for (int32 Frame = 0; Frame < FMath::RoundToInt32(Seconds / Dt); ++Frame)
			{
				Bench.Step(Dt);
				const TArray<FTransform>& Now = Bench.Core.GetPoser().GetComponent();
				for (int32 Bone = 0; Bone < Bench.Rig.Num(); ++Bone)
				{
					if (Bench.Rig.Names[Bone].ToString().StartsWith(TEXT("hair_")))
					{
						const int32 Parent = Bench.Rig.Parents[Bone];
						const double Length = FVector::Dist(Now[Bone].GetLocation(), Now[Parent].GetLocation());
						const double Made = Bench.Rig.RefLocal[Bone].GetLocation().Size();
						WorstLength = FMath::Max(WorstLength, FMath::Abs(Length - Made));
					}
				}
				const FVector Here = Now[Tip].GetRelativeTransform(Now[Head]).GetLocation();
				Trail.Add(Here);
				if (Trail.Num() > Span)
				{
					WorstSpeed = FMath::Max(WorstSpeed, FVector::Dist(Here, Trail.Last(Span)) * 30.0);
				}
				Last = Here;
				WorstSway = FMath::Max(WorstSway, FVector::Dist(Here, Rest));
				WorstSwingDeg = FMath::Max(WorstSwingDeg, SwingDeg(Bench.Rig, Now));
			}
		};
		Watch(1.0);
		TestTrue(TEXT("Hair hangs still over a still body") + At, WorstSway < 1.5);
		Bench.Wind = FVector(90.0, 90.0, 0.0);
		Bench.Go(0.0, true, false);
		Watch(1.0);
		Bench.Go(180.0, true, false);
		Watch(1.0);
		Bench.Intent.bJumpPressed = true;
		Watch(1.0);
		Bench.Halt();
		Sway.Add(WorstSway);
		AddInfo(FString::Printf(
		    TEXT("Hair%s: tip sways %.1f cm, %.0f degrees beyond her lean, fastest %.0f cm/s, length error %.4f cm"),
		    *At, WorstSway, WorstSwingDeg, WorstSpeed, WorstLength));
		TestTrue(TEXT("Hair keeps its length") + At, WorstLength < 0.01);
		TestTrue(TEXT("Hair moves, and stays heavy") + At, WorstSway > 2.0 && WorstSwingDeg < 30.0);
		TestTrue(TEXT("Hair never whips") + At, WorstSpeed < 400.0);
		Bench.Wind = FVector::ZeroVector;
		Watch(4.0);
		const double Settled = FVector::Dist(Last, Rest);
		TestTrue(TEXT("Hair comes to rest where it was combed") + At, Settled < 1.5);
	}
	TestTrue(TEXT("The sway is alike at 30 and 120 fps"), FMath::Abs(Sway[0] - Sway[2]) < 0.35 * Sway[2] + 0.5);
	return true;
}

/** T-ENG-52: missing or broken data leaves the reference pose, never a crash. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimMissingTest, "Murim.Runtime.HeroAnim.MissingAssets",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimMissingTest::RunTest(const FString&)
{
	AddExpectedMessagePlain(TEXT("Hero clips are unavailable"), ELogVerbosity::Warning,
	                        EAutomationExpectedMessageFlags::Contains, 0);
	FHeroBench Bare(false);
	Bare.Go(0.0, true, false);
	Bare.Run(2.0, 1.0 / 60.0);
	TestTrue(TEXT("With no clips at all the feet still step and hold"), Bare.Drift() <= GMaxDriftCm);
	for (const FTransform& Bone : Bare.Core.GetPoser().GetLocal())
	{
		TestFalse(TEXT("The pose stays finite"), Bone.ContainsNaN());
	}

	FMurimHeroClipSet Set;
	Set.bLoaded[static_cast<int32>(EMurimHeroClip::Walk)] = true;
	TestEqual(TEXT("A missing sprint falls back to the walk"), Set.Resolve(EMurimHeroClip::Sprint),
	          EMurimHeroClip::Walk);
	TestEqual(TEXT("A missing idle is the reference pose"), Set.Resolve(EMurimHeroClip::Idle), EMurimHeroClip::Count);

	const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("HeroAnimBad.json"));
	const TCHAR* const Good = TEXT("{\"schemaVersion\":1,\"clips\":[{\"name\":\"Jog\",\"asset\":\"A_HuaYan_Jog\",")
	    TEXT("\"loop\":true,\"durationSec\":0.667,\"speedCmPerSec\":380.0,\"strideCm\":253.3,")
	        TEXT("\"left\":[[0.0,0.28]],\"right\":[[0.5,0.78]]},{\"name\":\"SomethingLater\"}]}");
	FFileHelper::SaveStringToFile(Good, *Path);
	TestTrue(TEXT("A good file loads and skips clips it does not know"), Set.LoadFacts(Path));
	TestTrue(TEXT("The jog is listed"), Set.Fact(EMurimHeroClip::Jog).bListed);
	const FString Text(Good);
	for (const TPair<const TCHAR*, const TCHAR*>& Fault :
	     {TPair<const TCHAR*, const TCHAR*>(TEXT("0.667"), TEXT("0.0")),
	      TPair<const TCHAR*, const TCHAR*>(TEXT("[0.0,0.28]"), TEXT("[0.4,0.28]")),
	      TPair<const TCHAR*, const TCHAR*>(TEXT("A_HuaYan_Jog"), TEXT("../../Secret")),
	      TPair<const TCHAR*, const TCHAR*>(TEXT("\"schemaVersion\":1"), TEXT("\"schemaVersion\":2")),
	      TPair<const TCHAR*, const TCHAR*>(TEXT("\"clips\":["), TEXT("\"clips\":[7,"))})
	{
		FFileHelper::SaveStringToFile(Text.Replace(Fault.Key, Fault.Value), *Path);
		TestFalse(FString::Printf(TEXT("%s is refused"), Fault.Value), Set.LoadFacts(Path));
		TestFalse(TEXT("Nothing of a refused file is kept"), Set.Fact(EMurimHeroClip::Jog).bListed);
	}
	IFileManager::Get().Delete(*Path);
	TestFalse(TEXT("A missing file is refused"), Set.LoadFacts(Path));

	FMurimScopedTestWorld Scope;
	AActor* Actor = Scope.World ? Scope.World->SpawnActor<AActor>() : nullptr;
	if (!TestNotNull(TEXT("An actor to hold the mesh"), Actor))
	{
		return false;
	}
	USkeletalMeshComponent* Mesh = NewObject<USkeletalMeshComponent>(Actor);
	Mesh->SetAnimInstanceClass(UMurimHeroAnimInstance::StaticClass());
	Mesh->RegisterComponent();
	Mesh->TickComponent(1.0f / 60.0f, LEVELTICK_All, nullptr);
	TestNull(TEXT("Without a mesh there is no pose to make and no crash"), Mesh->GetAnimInstance());
	return true;
}

/** T-ENG-52: a teleport carries nothing over, and a pause holds the pose and resumes without a jump. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimTeleportTest, "Murim.Runtime.HeroAnim.TeleportAndPause",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimTeleportTest::RunTest(const FString&)
{
	constexpr double Dt = 1.0 / 60.0;
	FHeroBench Bench;
	Bench.Go(0.0, true, false);
	Bench.Run(1.37, Dt);

	const TArray<FTransform> Held = Bench.Core.GetPoser().GetLocal();
	const FMurimHeroMotion Motion = Bench.Model.GetMotion();
	for (int32 Frame = 0; Frame < 30; ++Frame)
	{
		Bench.Pose(Motion, 0.0);
	}
	double Moved = 0.0;
	for (int32 Bone = 0; Bone < Held.Num(); ++Bone)
	{
		const FTransform& Now = Bench.Core.GetPoser().GetLocal()[Bone];
		Moved = FMath::Max(Moved, FVector::Dist(Held[Bone].GetLocation(), Now.GetLocation()) +
		                              Held[Bone].GetRotation().AngularDistance(Now.GetRotation()));
	}
	TestTrue(TEXT("Pausing holds the pose"), Moved < 1.0e-6);
	Bench.ClearLog();
	Bench.Step(Dt);
	TestTrue(TEXT("Resuming goes on from there"), Bench.WorstTurnDegPerSec < GMaxJointDegPerSec);

	Bench.Root += FVector(5000.0, -3000.0, 0.0);
	Bench.Halt();
	Bench.Model.Reset(130.0);
	Bench.Feet[0] = Bench.Feet[1] = FFootLog{};
	Bench.WorstStretchCm = 0.0;
	Bench.Pose(Bench.Model.GetMotion(), Dt);
	const FMurimHeroPoseResult& Result = Bench.Core.GetResult();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		TestTrue(TEXT("Each foot stands under the hero on the first frame"),
		         Result.bPlanted[Side] && FVector::Dist2D(Result.Prints[Side].BallCm, Bench.Root) < 30.0);
	}
	Bench.Run(1.0, Dt);
	TestTrue(TEXT("Nothing drifts afterwards"), Bench.Drift() <= GMaxDriftCm && Bench.WorstStretchCm < 0.05);
	return true;
}

namespace
{
/** Her imported mesh on a plain actor, moved by the locomotion model over real boxes. */
class FAssetBench
{
public:
	explicit FAssetBench(USkeletalMesh* InMesh)
	{
		Actor = Scope.World->SpawnActor<AActor>();
		Mesh = NewObject<USkeletalMeshComponent>(Actor);
		Actor->SetRootComponent(Mesh);
		Mesh->SetSkeletalMesh(InMesh);
		Mesh->SetAnimInstanceClass(UMurimHeroAnimInstance::StaticClass());
		Mesh->RegisterComponent();
		Model.Reset(0.0);
	}

	UMurimHeroAnimInstance* Anim() const
	{
		return Cast<UMurimHeroAnimInstance>(Mesh->GetAnimInstance());
	}

	void AddBox(const FVector& TopCentre, const FVector& Size, double PitchDeg = 0.0)
	{
		AStaticMeshActor* Box = Scope.World->SpawnActor<AStaticMeshActor>();
		Box->SetMobility(EComponentMobility::Movable);
		Box->GetStaticMeshComponent()->SetStaticMesh(
		    LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		const FQuat Tilt = FRotator(PitchDeg, 0.0, 0.0).Quaternion();
		Box->SetActorTransform(
		    FTransform(Tilt, TopCentre - Tilt.RotateVector(FVector(0.0, 0.0, Size.Z * 0.5)), Size / 100.0));
	}

	/** The same shapes the plain benches use, now as collision. */
	void Build(const FCodeFloor& Shape)
	{
		Floor = Shape;
		AddBox(FVector(-1000.0, 0.0, 0.0), FVector(2000.0, 1000.0, 50.0));
		if (Shape.TreadCm > 0.0)
		{
			const int32 Steps = FMath::RoundToInt32(Shape.LengthCm / Shape.TreadCm);
			for (int32 Step = 0; Step < Steps; ++Step)
			{
				AddBox(FVector((Step + 0.5) * Shape.TreadCm, 0.0, (Step + 1) * Shape.RiseCm),
				       FVector(Shape.TreadCm, 1000.0, 60.0));
			}
		}
		else
		{
			const double PitchDeg = FMath::RadiansToDegrees(FMath::Atan(Shape.SlopeRise));
			AddBox(FVector(Shape.LengthCm * 0.5, 0.0, Shape.LengthCm * 0.5 * Shape.SlopeRise),
			       FVector(Shape.LengthCm / FMath::Cos(FMath::DegreesToRadians(PitchDeg)), 1000.0, 50.0), PitchDeg);
		}
	}

	void Step(const FMurimHeroIntent& Intent, double Dt)
	{
		FMurimHeroGround Ground;
		Ground.bStairs = Floor.TreadCm > 0.0 && Root.X > -10.0;
		Ground.TreadDepthCm = Floor.TreadCm;
		Ground.RiseCm = Intent.MoveDir.X < 0.0 ? -Floor.RiseCm : Floor.RiseCm;
		const FMurimHeroMotion& Motion = Model.Step(Dt, Intent, Ground);
		Root.X += Motion.VelocityCmPerSec.X * Dt;
		Root.Y += Motion.VelocityCmPerSec.Y * Dt;
		Root.Z = Floor.BodyHeightAt(Root.X);
		Model.CommitResolved(Motion.VelocityCmPerSec, 0.0, Dt);
		Actor->SetActorLocationAndRotation(Root, FRotator(0.0, Motion.FacingYawDeg, 0.0));
		Anim()->DriveWith(Model.GetMotion());
		Mesh->TickAnimation(static_cast<float>(Dt), false);
		Mesh->RefreshBoneTransforms();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			Measure(Feet[Side], Side == 0);
		}
		++Frames;
	}

	FMurimScopedTestWorld Scope;
	AActor* Actor = nullptr;
	USkeletalMeshComponent* Mesh = nullptr;
	FMurimHeroLocomotionModel Model;
	FCodeFloor Floor;
	FVector Root = FVector::ZeroVector;
	FFootLog Feet[2];
	double WorstFloatCm = 0.0; // Of a planted sole over or under the drawn surface
	double WorstBallCm = 0.0;  // Between the reported sole and the finished ball joint
	int32 Frames = 0;

private:
	void Measure(FFootLog& Log, bool bLeft)
	{
		FVector Sole;
		const bool bPlanted = Anim()->GetFootContact(bLeft, Sole);
		if (bPlanted)
		{
			Log.AnchorCm = Log.bWas ? Log.AnchorCm : Sole;
			Log.Strikes += Log.bWas ? 0 : 1;
			Log.WorstDriftCm = FMath::Max(Log.WorstDriftCm, FVector::Dist(Sole, Log.AnchorCm));
			++Log.PlantedFrames;
			WorstFloatCm = FMath::Max(WorstFloatCm, FMath::Abs(Sole.Z - Floor.HeightAt(Sole.X)));
			const FVector Ball = Mesh->GetBoneLocation(bLeft ? TEXT("ball_l") : TEXT("ball_r"));
			WorstBallCm = FMath::Max(WorstBallCm, FVector::Dist(Ball, Sole));
		}
		Log.bWas = bPlanted;
	}
};
} // namespace

namespace
{
const TCHAR* const GHeroMeshPath = TEXT("/Game/Characters/HuaYan/SK_HuaYan");
const TCHAR* const GHeroClipFolder = TEXT("/Game/Characters/HuaYan/Animations/A_HuaYan_");
} // namespace

/**
 * T-ENG-48 on her imported mesh and clips, through the engine: traces, sampling, evaluation and GetFootContact.
 * Without the assets nothing can be proven. The result then carries NOT_PROVEN in its own name, so a list of passes
 * cannot hide it.
 */
IMPLEMENT_COMPLEX_AUTOMATION_TEST(FMurimHeroAnimAssetsTest, "Murim.Runtime.HeroAnim.ImportedAssets",
                                  GMurimHeroAnimTestFlags)
void FMurimHeroAnimAssetsTest::GetTests(TArray<FString>& OutBeautifiedNames, TArray<FString>& OutTestCommands) const
{
	const bool bMesh = FPackageName::DoesPackageExist(GHeroMeshPath);
	const bool bClips = FPackageName::DoesPackageExist(FString(GHeroClipFolder) + TEXT("Jog"));
	OutBeautifiedNames.Add(bMesh && bClips ? TEXT("OnTheRealMesh")
	                       : bMesh         ? TEXT("NOT_PROVEN_clips_not_imported")
	                                       : TEXT("NOT_PROVEN_mesh_not_imported"));
	OutTestCommands.Add(bMesh && bClips ? TEXT("run") : TEXT("missing"));
}

bool FMurimHeroAnimAssetsTest::RunTest(const FString& Parameters)
{
	if (Parameters != TEXT("run"))
	{
		AddWarning(TEXT("NOT PROVEN: SK_HuaYan or her clips are not imported in this checkout. Nothing was checked."));
		return true;
	}
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, GHeroMeshPath);
	if (!TestNotNull(TEXT("SK_HuaYan loads"), Mesh))
	{
		return false;
	}
	constexpr double Dt = 1.0 / 60.0;
	FCodeFloor Flat;
	FCodeFloor Ramp;
	Ramp.SlopeRise = 0.2126;
	FCodeFloor Stairs;
	Stairs.TreadCm = 29.5;
	Stairs.RiseCm = 17.9;
	const TPair<const TCHAR*, FCodeFloor*> Grounds[] = {
	    {TEXT("flat"), &Flat}, {TEXT("12 degree ramp"), &Ramp}, {TEXT("public flight"), &Stairs}};
	for (const TPair<const TCHAR*, FCodeFloor*>& Ground : Grounds)
	{
		for (const FGaitRow& Gait : GGaits)
		{
			FAssetBench Bench(Mesh);
			Ground.Value->LengthCm = Ground.Value->TreadCm > 0.0 ? Ground.Value->TreadCm * 60.0 : 3000.0;
			Bench.Build(*Ground.Value);
			Bench.Root.X = -150.0;
			if (!TestNotNull(TEXT("The mesh has the hero's anim instance"), Bench.Anim()))
			{
				return false;
			}
			TestEqual(TEXT("Every clip is loaded"), Bench.Anim()->GetLoadedClipCount(), GMurimHeroClipCount);
			FMurimHeroIntent Intent;
			Intent.MoveDir = FMurimVec2{1.0, 0.0};
			Intent.bSprint = Gait.bSprint;
			Intent.bWalk = Gait.bWalk;
			for (int32 Frame = 0; Frame < 240; ++Frame)
			{
				Bench.Step(Intent, Dt);
			}
			const FString What = FString::Printf(TEXT("%s, %s"), Gait.Name, Ground.Key);
			const double Drift = FMath::Max(Bench.Feet[0].WorstDriftCm, Bench.Feet[1].WorstDriftCm);
			const double Share = 0.5 * (Bench.Feet[0].PlantedFrames + Bench.Feet[1].PlantedFrames) / Bench.Frames;
			AddInfo(
			    FString::Printf(TEXT("%s: drift %.3f cm, planted %.0f%%, strikes %d/%d, sole off the surface %.2f cm, "
			                         "sole to ball joint %.2f cm"),
			                    *What, Drift, Share * 100.0, Bench.Feet[0].Strikes, Bench.Feet[1].Strikes,
			                    Bench.WorstFloatCm, Bench.WorstBallCm));
			TestTrue(What + TEXT(": a planted foot stays within 3 cm"), Drift <= GMaxDriftCm);
			TestTrue(What + TEXT(": the feet are planted often enough"), Share >= Gait.MinPlanted * 0.6);
			TestTrue(What + TEXT(": planted soles rest on what is drawn"), Bench.WorstFloatCm < 1.5);
			TestTrue(What + TEXT(": the reported sole is under the real ball joint"), Bench.WorstBallCm < 12.0);
		}
	}
	return true;
}

#endif

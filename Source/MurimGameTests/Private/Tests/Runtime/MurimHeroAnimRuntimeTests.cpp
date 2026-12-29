#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AttributesRuntime.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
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
#include "Hero/MurimHeroAnimProxy.h"
#include "Hero/MurimHeroHair.h"
#include "Hero/MurimHeroStairProbe.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "MurimHeroLocomotionModel.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif
#include "Tests/Runtime/MurimTestWorldHelper.h"

namespace
{
constexpr EAutomationTestFlags GMurimHeroAnimTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr double GTimeSteps[] = {1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0};
constexpr double GMaxDriftCm = 3.0;
constexpr double GMaxTurnDropCm = 5.0; // Below the lowest hip position in the steady gait
constexpr double GInStoneCm = 2.0;
constexpr double GLongestHangSec = 0.34;  // 0.3 s and the frame it is seen in at 30 fps
constexpr double GLeastHeldShare = 0.9;   // Of the time the score wants the foot down
constexpr double GLeastHeldTurning = 0.8; // With a step in every turn
constexpr double GStepClearCm = 2.0;      // A sole this far off the floor has been lifted. Anything lower slides
// The joint sits 3 cm over the sole, and at a heel strike the toes point up by 28 degrees at most: 10.7 cm, and a
// margin.
constexpr double GSlabCm = 60.0;
constexpr double GSoleToBallCm = 12.0;
constexpr double GHairInsideCm = 2.0; // The strands reach 3 to 4 cm around a joint, so this still shows no skin through
// Off the line of her back, which leans some 20 degrees itself. In the lead reference her hair streams almost level
// just after a turn. Measured here are 28 at a sprint, 34 in a jump and 54 in a reversal. Much more, and heavy hair
// flies up.
constexpr double GMaxHairSwingDeg = 38.0;
constexpr double GMaxHairSwingReversingDeg = 57.0;
constexpr double GMaxHipsOffDeg = 60.0; // Between the drawn hips and the way the movement model faces, even in a pivot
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
    {TEXT("hair_back_01"), TEXT("head"), -8.5, -0.3, 147.0},
    {TEXT("hair_back_02"), TEXT("hair_back_01"), -10.0, -0.3, 139.5},
    {TEXT("hair_back_03"), TEXT("hair_back_02"), -10.8, -0.3, 132.0},
    {TEXT("hair_back_04"), TEXT("hair_back_03"), -11.2, -0.3, 124.5},
    {TEXT("hair_back_05"), TEXT("hair_back_04"), -10.8, -0.3, 116.5},
    {TEXT("hair_back_06"), TEXT("hair_back_05"), -10.6, -0.3, 108.5},
    {TEXT("hair_backl_01"), TEXT("head"), -7.5, -4.6, 147.0},
    {TEXT("hair_backl_02"), TEXT("hair_backl_01"), -9.2, -5.2, 139.5},
    {TEXT("hair_backl_03"), TEXT("hair_backl_02"), -10.0, -5.6, 132.0},
    {TEXT("hair_backl_04"), TEXT("hair_backl_03"), -10.4, -5.8, 124.5},
    {TEXT("hair_backl_05"), TEXT("hair_backl_04"), -10.2, -6.0, 116.5},
    {TEXT("hair_backl_06"), TEXT("hair_backl_05"), -10.2, -6.2, 108.5},
    {TEXT("hair_backr_01"), TEXT("head"), -7.5, 3.9, 147.0},
    {TEXT("hair_backr_02"), TEXT("hair_backr_01"), -9.2, 4.5, 139.5},
    {TEXT("hair_backr_03"), TEXT("hair_backr_02"), -10.0, 4.9, 132.0},
    {TEXT("hair_backr_04"), TEXT("hair_backr_03"), -10.4, 5.1, 124.5},
    {TEXT("hair_backr_05"), TEXT("hair_backr_04"), -10.2, 5.3, 116.5},
    {TEXT("hair_backr_06"), TEXT("hair_backr_05"), -10.2, 5.5, 108.5},
    {TEXT("hair_outl_01"), TEXT("head"), -4.0, -7.8, 147.0},
    {TEXT("hair_outl_02"), TEXT("hair_outl_01"), -6.2, -9.7, 139.5},
    {TEXT("hair_outl_03"), TEXT("hair_outl_02"), -7.8, -10.8, 132.0},
    {TEXT("hair_outl_04"), TEXT("hair_outl_03"), -8.8, -11.6, 124.5},
    {TEXT("hair_outl_05"), TEXT("hair_outl_04"), -9.2, -12.4, 116.5},
    {TEXT("hair_outl_06"), TEXT("hair_outl_05"), -9.6, -13.1, 108.5},
    {TEXT("hair_outr_01"), TEXT("head"), -4.0, 7.1, 147.0},
    {TEXT("hair_outr_02"), TEXT("hair_outr_01"), -6.2, 9.0, 139.5},
    {TEXT("hair_outr_03"), TEXT("hair_outr_02"), -7.8, 10.1, 132.0},
    {TEXT("hair_outr_04"), TEXT("hair_outr_03"), -8.8, 10.9, 124.5},
    {TEXT("hair_outr_05"), TEXT("hair_outr_04"), -9.2, 11.7, 116.5},
    {TEXT("hair_outr_06"), TEXT("hair_outr_05"), -9.6, 12.4, 108.5},
    {TEXT("hair_sidel_01"), TEXT("head"), 7.0, -7.4, 153.0},
    {TEXT("hair_sidel_02"), TEXT("hair_sidel_01"), 5.0, -8.2, 148.0},
    {TEXT("hair_sidel_03"), TEXT("hair_sidel_02"), 3.3, -8.8, 143.0},
    {TEXT("hair_sidel_04"), TEXT("hair_sidel_03"), 2.6, -9.3, 137.5},
    {TEXT("hair_sidel_05"), TEXT("hair_sidel_04"), 3.4, -9.9, 132.0},
    {TEXT("hair_sider_01"), TEXT("head"), 7.0, 6.7, 153.0},
    {TEXT("hair_sider_02"), TEXT("hair_sider_01"), 5.0, 7.5, 148.0},
    {TEXT("hair_sider_03"), TEXT("hair_sider_02"), 3.3, 8.1, 143.0},
    {TEXT("hair_sider_04"), TEXT("hair_sider_03"), 2.6, 8.6, 137.5},
    {TEXT("hair_sider_05"), TEXT("hair_sider_04"), 3.4, 9.2, 132.0},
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
    {EMurimHeroClip::Jog, 380.0, 3.3, 0.35, 18.0, 9.0},
    {EMurimHeroClip::Sprint, 590.0, 3.75, 0.24, 30.0, 20.0},
    // Speeds and contacts on a flight as in HeroAnimation.json. A walk stretched over three treads is nobody's step.
    {EMurimHeroClip::StairUpWalk, 59.0, 2.0, 0.60, 8.0, 4.0},
    {EMurimHeroClip::StairDownWalk, 59.0, 2.0, 0.60, 6.0, 0.0},
    {EMurimHeroClip::StairUpJog, 177.0, 3.0, 0.38, 14.0, 10.0},
    {EMurimHeroClip::StairDownJog, 177.0, 3.0, 0.36, 10.0, 2.0},
    {EMurimHeroClip::StairUpSprint, 331.88, 3.75, 0.31, 20.0, 16.0},
    {EMurimHeroClip::StairDownSprint, 331.88, 3.75, 0.32, 14.0, 4.0},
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
	/**
	 * InStrikeDeg: how far the toes point up when a foot lands on its heel, as in a real walk. Upright: the walk rises
	 * over a leg that is all but straight, and sinks with both feet down.
	 */
	explicit FCodeKit(double ForwardYawDeg, double InStrikeDeg = 0.0, bool bInUpright = false)
	    : Rig(MakeRig(ForwardYawDeg)), StrikeDeg(InStrikeDeg), bUpright(bInUpright)
	{
		Spine01Bone = Rig.Names.IndexOfByKey(FName(TEXT("spine_01")));
		UpperArmLBone = Rig.Names.IndexOfByKey(FName(TEXT("upperarm_l")));
		UpperArmRBone = Rig.Names.IndexOfByKey(FName(TEXT("upperarm_r")));
		NonHairBones.Reserve(Rig.Num());
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			if (!Rig.Names[Bone].ToString().StartsWith(TEXT("hair_")))
			{
				NonHairBones.Add(Bone);
			}
		}
	}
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
			Fact.Planted[0].Add(FMurimHeroWindow{0.0, GroundOf(Loop)});
			Fact.Planted[1].Add(FMurimHeroWindow{0.5, 0.5 + GroundOf(Loop)});
			Out.bLoaded[static_cast<int32>(Loop.Clip)] = true;
		}
		const TPair<EMurimHeroClip, double> Others[] = {{EMurimHeroClip::Idle, 6.0},
		                                                {EMurimHeroClip::JumpRunL, 0.67},
		                                                {EMurimHeroClip::JumpRunR, 0.67},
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
				const double Half = 0.5 * GroundOf(Loop) * Stride;
				Prints[0] = LoopPrint(Loop, Time01, -10.0);
				Prints[1] = LoopPrint(Loop, Time01 + 0.5, 10.0);
				PelvisDrop = 77.0 - FMath::Sqrt(FMath::Max(100.0, 77.0 * 77.0 - Half * Half)) + 1.0;
				PelvisDrop = FMath::Min(PelvisDrop, 14.0);
				Lean = Loop.LeanDeg;
				ArmDeg = Loop.LeanDeg * 2.0 * FMath::Sin(2.0 * UE_DOUBLE_PI * Time01);
				if (IsUpright(Loop))
				{
					PelvisDrop = 3.9 + 2.6 * FMath::Cos(4.0 * UE_DOUBLE_PI * (Time01 - 0.06));
				}
			}
		}
		if (Clip == EMurimHeroClip::JumpRunL || Clip == EMurimHeroClip::JumpRunR || Clip == EMurimHeroClip::Fall)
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
	bool IsUpright(const FCodeLoop& Loop) const
	{
		return bUpright && Loop.Clip == EMurimHeroClip::Walk;
	}
	/** Upright, a leg reaches less far back, so the ball leaves the ground sooner. */
	double GroundOf(const FCodeLoop& Loop) const
	{
		return IsUpright(Loop) ? 0.54 : Loop.Ground;
	}

	FMurimHeroPrint LoopPrint(const FCodeLoop& Loop, double Phase, double RightCm) const
	{
		const double Ground = GroundOf(Loop);
		const double Stride = Loop.Speed * 2.0 / Loop.StepsPerSec;
		const double Front = 0.5 * Ground * Stride;
		const double P = FMath::Frac(Phase);
		FMurimHeroPrint Print;
		Print.BallCm = FVector(Front - P * Stride, RightCm, 0.0);
		Print.PitchDeg = StrikeDeg * (1.0 - MurimHeroMath::Ease(P / (0.25 * Ground))); // Rolls flat
		// Then the heel comes up over the ball, in time for the leg to stay in reach.
		const double HeelUp = IsUpright(Loop) ? 56.0 : 0.0;
		Print.PitchDeg -= HeelUp * MurimHeroMath::Ease((P / Ground - 0.6) / 0.4);
		if (P > Ground)
		{
			const double Alpha = (P - Ground) / (1.0 - Ground);
			Print.BallCm.X = FMath::Lerp(-Front, Front, MurimHeroMath::Ease(Alpha));
			Print.BallCm.Z = Loop.ArcCm * FMath::Sin(UE_DOUBLE_PI * Alpha);
			Print.PitchDeg = -30.0 * FMath::Sin(UE_DOUBLE_PI * Alpha) +
			                 StrikeDeg * MurimHeroMath::Ease((Alpha - 0.3) / 0.5) -
			                 HeelUp * (1.0 - MurimHeroMath::Ease(Alpha / 0.6));
		}
		return Print;
	}

	void Bake(FMurimHeroPrint (&Prints)[2], double PelvisDrop, double LeanDeg, double ArmDeg,
	          TArray<FTransform>& OutLocal) const
	{
		const FQuat Face = MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
		const FVector Side = Face.GetRightVector();
		TArray<FTransform> Component;
		Component.SetNumUninitialized(Rig.Num());
		OutLocal = Rig.RefLocal;
		for (const int32 Bone : NonHairBones)
		{
			Component[Bone] = Bone == 0 ? OutLocal[0] : OutLocal[Bone] * Component[Rig.Parents[Bone]];
			const double Pitch = Bone == Spine01Bone     ? LeanDeg
			                     : Bone == UpperArmLBone ? -ArmDeg
			                     : Bone == UpperArmRBone ? ArmDeg
			                                             : 0.0;
			if (Bone == Rig.Pelvis)
			{
				Component[Bone].AddToTranslation(FVector(0.0, 0.0, -PelvisDrop));
			}
			if (Pitch != 0.0)
			{
				Component[Bone].SetRotation(FQuat(Side, FMath::DegreesToRadians(Pitch)) *
				                            Component[Bone].GetRotation());
			}
		}
		for (int32 Leg = 0; Leg < 2; ++Leg)
		{
			Prints[Leg].BallCm = Face.RotateVector(Prints[Leg].BallCm);
			Prints[Leg].YawDeg += Rig.ForwardYawDeg;
			FMurimHeroLegSolve::LeanToReach(Rig.Legs[Leg], Component[Rig.Legs[Leg].Thigh].GetLocation(),
			                                FVector::UpVector, bUpright ? 75.4 : 75.0, Prints[Leg]);
			FMurimHeroLegSolve::Apply(Rig, Rig.Legs[Leg], Rig.Legs[Leg].FootOf(Prints[Leg], FVector::UpVector),
			                          OutLocal, Component);
		}
		for (const int32 Bone : NonHairBones)
		{
			if (Bone > 0)
			{
				OutLocal[Bone] = Component[Bone].GetRelativeTransform(Component[Rig.Parents[Bone]]);
			}
		}
	}

	FMurimHeroRig Rig;
	double StrikeDeg;
	bool bUpright;
	int32 Spine01Bone = INDEX_NONE;
	int32 UpperArmLBone = INDEX_NONE;
	int32 UpperArmRBone = INDEX_NONE;
	TArray<int32> NonHairBones;
};

/** The clips every bench uses unless a test brings its own. */
const IHeroKit* GHeroKit = nullptr;

const FCodeKit& DefaultCodeKit()
{
	static const FCodeKit Code(90.0);
	return Code;
}

const FMurimHeroClipSet& DefaultMeasuredClips()
{
	static const FMurimHeroClipSet Measured = []()
	{
		const FCodeKit& Code = DefaultCodeKit();
		FMurimHeroClipSet Set;
		Code.Fill(Set);
		Set.Measure(Code.GetRig(),
		            [&Code](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { Code.Sample(Clip, At, Out); });
		return Set;
	}();
	return Measured;
}

const IHeroKit& HeroKit()
{
	return GHeroKit ? *GHeroKit : static_cast<const IHeroKit&>(DefaultCodeKit());
}

void FinishHeroAnimStaticMeshCompilation(UStaticMesh* Mesh = nullptr)
{
#if WITH_EDITOR
	if (Mesh)
	{
		FStaticMeshCompilingManager::Get().FinishCompilation({Mesh});
	}
	else
	{
		FStaticMeshCompilingManager::Get().FinishAllCompilation();
	}
#else
	(void)Mesh;
#endif
}

// --- Floors ---------------------------------------------------------------------------------------------------------

/**
 * A cut through the public flight in the city, in the triangles the game traces. They are the simplified ones, so the
 * edges are ragged: the last steps of one flight, the short landing with its joints, the trench before the next flight
 * and the paving above. Way ahead and height in cm.
 */
const FVector2D GCityCut[] = {
    {0.0, 9.8},     {4.0, 9.8},     {4.5, 10.7},    {5.0, 18.4},    {7.0, 25.9},    {34.0, 25.8},   {34.5, 35.5},
    {36.0, 35.5},   {36.5, 42.6},   {63.0, 42.8},   {63.5, 52.2},   {64.5, 52.2},   {65.0, 59.7},   {92.5, 59.8},
    {93.0, 68.8},   {94.5, 69.8},   {95.0, 76.4},   {121.5, 76.0},  {122.0, 85.5},  {133.5, 85.7},  {153.5, 93.2},
    {154.5, 91.9},  {158.0, 92.2},  {158.5, 86.6},  {161.0, 86.6},  {161.5, 91.5},  {168.5, 92.6},  {215.5, 93.1},
    {216.0, 88.3},  {216.5, 88.3},  {217.0, 94.4},  {218.0, 94.5},  {270.5, 95.4},  {271.0, 90.6},  {271.5, 90.0},
    {277.5, 90.2},  {278.0, 105.9}, {279.5, 106.9}, {280.0, 113.2}, {306.5, 113.2}, {307.0, 122.2}, {308.0, 122.2},
    {308.5, 129.5}, {335.0, 129.5}, {335.5, 138.6}, {336.5, 138.6}, {337.0, 145.8}, {363.5, 145.7}, {364.0, 155.0},
    {365.0, 155.0}, {365.5, 162.0}, {392.5, 161.4}, {393.0, 171.3}, {394.0, 171.3}, {394.5, 173.4}, {395.0, 178.7},
    {421.0, 178.7}, {421.5, 187.7}, {422.0, 187.7}, {422.5, 194.9}, {449.5, 195.5}, {450.0, 204.0}, {451.0, 204.0},
    {452.0, 211.2}, {478.0, 211.4}, {478.5, 220.4}, {479.5, 220.4}, {480.0, 222.0}, {480.5, 227.5}, {501.5, 227.3},
    {507.0, 224.7}, {507.5, 236.8}, {508.5, 237.7}, {509.0, 244.0}, {535.5, 244.1}, {536.0, 253.1}, {537.0, 253.1},
    {537.5, 260.4}, {564.0, 260.5}, {564.5, 269.5}, {565.5, 269.8}, {566.0, 276.3}, {566.5, 276.6}, {596.0, 276.4},
    {596.5, 267.5}, {619.5, 272.0}, {631.5, 271.0}, {632.0, 277.3}, {632.5, 277.4}, {675.5, 279.2}, {676.0, 275.8},
    {676.5, 270.2}, {678.0, 270.2}, {678.5, 278.0}, {680.0, 279.5}, {707.5, 281.3}, {755.0, 281.2}, {755.5, 280.8},
    {758.0, 273.0}, {758.5, 272.4}, {768.0, 272.4}, {768.5, 280.5}, {800.0, 281.3}};
/** The line her body follows over it, and where the movement model says she is on stairs. */
const FVector2D GCityBody[] = {{-9.0, 8.7}, {136.5, 92.0}, {264.0, 95.2}, {580.5, 275.5}, {800.0, 280.2}};
constexpr double GCityFlights[][2] = {{-9.0, 126.0}, {268.0, 571.0}};

double HeightOn(TConstArrayView<FVector2D> Line, double X)
{
	int32 Next = 0;
	while (Next < Line.Num() && Line[Next].X <= X)
	{
		++Next;
	}
	if (Next == 0 || Next == Line.Num())
	{
		return Line[Next == 0 ? 0 : Next - 1].Y;
	}
	const FVector2D& From = Line[Next - 1];
	const FVector2D& To = Line[Next];
	return FMath::Lerp(From.Y, To.Y, (X - From.X) / (To.X - From.X));
}

/** Level ground, then a ramp or a flight along +X from the origin, then level ground again. */
class FCodeFloor final : public IMurimHeroFloor
{
public:
	static constexpr double BodyRadiusCm = 34.0;
	double SlopeRise = 0.0; // Rise per centimetre for a ramp
	double TreadCm = 0.0;   // Above zero for steps
	double RiseCm = 0.0;
	double LengthCm = 1.0e6;
	bool bNothing = false;
	bool bCity = false;    // The cut through the public flight instead of even boxes
	double PavingCm = 0.0; // Every other slab lies this much higher
	double FallCm = 0.0;   // Each slab lies this much lower than the one before. Below zero it is higher
	double LedgeCm = 0.0;  // Above zero: level ground that ends at the origin and goes on this much lower
	double TopCm = 0.0;    // Above zero: a wall this wide with nothing beside it, or a post when bPost is set
	bool bPost = false;
	double JointAtCm = 1.0e6; // A joint between the slabs, 3 cm wide, that runs along her way under one foot

	double HeightAt(double X) const
	{
		if (bCity)
		{
			return HeightOn(GCityCut, X);
		}
		if (LedgeCm > 0.0)
		{
			return X < 0.0 ? 0.0 : -LedgeCm;
		}
		if (PavingCm > 0.0)
		{
			return FMath::Fmod(FMath::Abs(X), 60.0) < 30.0 ? 0.0 : PavingCm;
		}
		if (FallCm != 0.0)
		{
			return -FallCm * FMath::FloorToDouble(X / GSlabCm);
		}
		const double Along = FMath::Clamp(X, 0.0, LengthCm);
		if (TreadCm <= 0.0)
		{
			return Along * SlopeRise;
		}
		// The landing lies where the line of the body ends, level with the last tread and not a step above it.
		const double Top = LengthCm / TreadCm;
		return X < 0.0 ? 0.0 : FMath::Min(FMath::FloorToDouble(Along / TreadCm) + 1.0, Top) * RiseCm;
	}
	/** The line a body follows: the slope itself, or the middle of the steps. */
	double BodyHeightAt(double X) const
	{
		if (bCity)
		{
			return HeightOn(GCityBody, X);
		}
		if (LedgeCm > 0.0)
		{
			// Her capsule still stands on the edge, but its round base sinks as its middle goes out over the drop.
			const double Out = FMath::Clamp(X, 0.0, BodyRadiusCm);
			return FMath::Max(-LedgeCm, FMath::Sqrt(FMath::Square(BodyRadiusCm) - Out * Out) - BodyRadiusCm);
		}
		if (PavingCm > 0.0)
		{
			return 0.5 * PavingCm;
		}
		if (FallCm != 0.0)
		{
			return -FallCm * (X / GSlabCm - 0.5);
		}
		return TreadCm > 0.0 ? FMath::Clamp(X + 0.5 * TreadCm, 0.0, LengthCm) / TreadCm * RiseCm : HeightAt(X);
	}
	bool IsStairsAt(double X) const
	{
		if (bCity)
		{
			return (X > GCityFlights[0][0] && X < GCityFlights[0][1]) ||
			       (X > GCityFlights[1][0] && X < GCityFlights[1][1]);
		}
		return TreadCm > 0.0 && X > -10.0 && X < LengthCm;
	}
	/** The slab under a point. A joint narrower than this is wide does not count. */
	double SlabAt(double X) const
	{
		const double Before = HeightAt(X - 4.0);
		const double Here = HeightAt(X);
		const double After = HeightAt(X + 4.0);
		return FMath::Max(FMath::Min(Before, Here), FMath::Min(FMath::Max(Before, Here), After));
	}
	virtual bool FindTop(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm,
	                     FVector& OutNormal) const override
	{
		if (TopCm > 0.0)
		{
			const bool bOver = FMath::Abs(AtCm.X) < 0.5 * TopCm && (!bPost || FMath::Abs(AtCm.Y) < 0.5 * TopCm);
			OutCm = FVector(AtCm.X, AtCm.Y, 0.0);
			OutNormal = FVector::UpVector;
			return bOver && FMath::Abs(AtCm.Z) <= FMath::Max(UpCm, DownCm);
		}
		const double Top = HeightAt(AtCm.X) - (FMath::Abs(AtCm.Y - JointAtCm) < 1.5 ? 6.5 : 0.0);
		OutCm = FVector(AtCm.X, AtCm.Y, Top);
		const bool bSlope = TreadCm <= 0.0 && AtCm.X > 0.0 && AtCm.X < LengthCm;
		OutNormal = bSlope ? FVector(-SlopeRise, 0.0, 1.0).GetSafeNormal() : FVector::UpVector;
		return !bNothing && Top <= AtCm.Z + UpCm && Top >= AtCm.Z - DownCm;
	}
	virtual double ClearLength(const FVector& FromCm, const FVector& ToCm, double) const override
	{
		const double Far = FVector::Dist(FromCm, ToCm);
		for (double At = 0.0; At < Far; At += 0.1)
		{
			if (HeightAt(FMath::Lerp(FromCm.X, ToCm.X, At / Far)) > FMath::Lerp(FromCm.Z, ToCm.Z, At / Far))
			{
				return At;
			}
		}
		return Far;
	}
};

// --- The hero in a box ----------------------------------------------------------------------------------------------

/**
 * How far the drawn body is turned from the way she is meant to face. Read from joint positions alone, never from the
 * rig's own idea of forward: drift, reach and knees all compare the body with itself, so a body turned as a whole
 * passes every one of them.
 */
struct FFacingLog
{
	double HipsSum = 0.0;
	double WorstHips = 0.0;
	double FeetSum = 0.0;
	double WorstFoot = 0.0;
	int32 Poses = 0;
	int32 Soles = 0;

	void AddHips(const FVector& LeftHip, const FVector& RightHip, double FacingYawDeg)
	{
		const FVector Across = RightHip - LeftHip;
		const double Off =
		    FRotator::NormalizeAxis(FMath::RadiansToDegrees(FMath::Atan2(Across.Y, Across.X)) - 90.0 - FacingYawDeg);
		HipsSum += Off;
		WorstHips = FMath::Max(WorstHips, FMath::Abs(Off));
		++Poses;
	}
	void AddSole(const FVector& Ankle, const FVector& Ball, double FacingYawDeg)
	{
		const FVector Along = Ball - Ankle;
		if (Along.Size2D() < 5.0)
		{
			return; // Up on the toes the ankle stands over the ball, and the line between them points nowhere
		}
		const double Off =
		    FRotator::NormalizeAxis(FMath::RadiansToDegrees(FMath::Atan2(Along.Y, Along.X)) - FacingYawDeg);
		FeetSum += Off;
		WorstFoot = FMath::Max(WorstFoot, FMath::Abs(Off));
		++Soles;
	}
	double MeanHips() const
	{
		return Poses > 0 ? HipsSum / Poses : 180.0;
	}
	double MeanFoot() const
	{
		return Soles > 0 ? FeetSum / Soles : 180.0;
	}
	bool IsAhead() const
	{
		return FMath::Abs(MeanHips()) < 10.0 && WorstHips < 30.0 && FMath::Abs(MeanFoot()) < 12.0 && WorstFoot < 45.0;
	}
	FString ToText() const
	{
		return FString::Printf(TEXT("hips %+.1f degrees off her facing (worst %.1f), planted feet %+.1f (worst %.1f)"),
		                       MeanHips(), WorstHips, MeanFoot(), WorstFoot);
	}
};

/**
 * One foot on its floor, judged by where the sole is and nothing else. No window, no flag and no word of the solver, so
 * a contact cut short on paper cannot hide a foot that is still dragged along. The playtest uses the same definition.
 */
struct FFloorLog
{
	static constexpr double EdgeSec =
	    1.0 / 30.0; // Touch-down and lift-off, in time, so every frame rate is judged alike

	void Add(const FMurimHeroFootReport& Foot, double Sec)
	{
		++Frames;
		if (FMath::IsNaN(Foot.FloorZCm)) // A foot kicked up further than the report looks for a floor
		{
			++NoFloor;
			End();
			return;
		}
		const double Height = Foot.SoleCm.Z - Foot.FloorZCm;
		if (Height < LowestCm)
		{
			LowestCm = Height;
			LowestSec = Sec;
		}
		if (Height > GStepClearCm)
		{
			End();
			return;
		}
		if (Run.IsEmpty())
		{
			CountStride();
		}
		++LowFrames;
		Run.Emplace(Foot.SoleCm.X, Foot.SoleCm.Y, Sec);
	}

	/** Closes the contact that is running. Also called where a recording is cut. */
	void End()
	{
		int32 First = INDEX_NONE;
		double Whole = 0.0;
		for (int32 Index = 0; Index < Run.Num(); ++Index)
		{
			Whole = FMath::Max(Whole, FVector::Dist2D(Run[Index], Run[0]));
			const bool bEdge =
			    Run[Index].Z - Run[0].Z < EdgeSec - 1.0e-6 || Run.Last().Z - Run[Index].Z < EdgeSec - 1.0e-6;
			if (bEdge)
			{
				continue;
			}
			First = First == INDEX_NONE ? Index : First;
			const double Moved = FVector::Dist2D(Run[Index], Run[First]);
			if (Moved > WorstDragCm)
			{
				WorstDragCm = Moved;
				Where = FString::Printf(TEXT("%.2f s, %.2f of %.2f s into the contact"), Run[Index].Z,
				                        Run[Index].Z - Run[0].Z, Run.Last().Z - Run[0].Z);
			}
		}
		WorstWholeCm = FMath::Max(WorstWholeCm, Whole);
		const bool bBrush = First == INDEX_NONE && !Run.IsEmpty();
		Brushes += bBrush ? 1 : 0;
		WorstBrushCm = bBrush ? FMath::Max(WorstBrushCm, Whole) : WorstBrushCm;
		Contacts += First != INDEX_NONE ? 1 : 0;
		Run.Reset();
	}

	/** From the first touch-down to the last, so that part of a stride at either end does not tip the balance. */
	double Share() const
	{
		return StrideFrames > 0 ? static_cast<double>(StrideLow) / StrideFrames : 0.0;
	}
	FString ToText() const
	{
		return FString::Printf(TEXT("on the floor %.1f%% in %d contacts, drag %.2f cm (%s), whole contact %.1f cm, "
		                            "%d brushes up to %.1f cm, lowest %.2f cm at %.2f s, no floor %d"),
		                       100.0 * Share(), Contacts, WorstDragCm, *Where, WorstWholeCm, Brushes, WorstBrushCm,
		                       LowestCm, LowestSec, NoFloor);
	}

	double WorstDragCm = 0.0;
	double WorstWholeCm = 0.0;
	double WorstBrushCm = 0.0;
	double LowestCm = 0.0;
	double LowestSec = 0.0;
	int32 Contacts = 0;
	int32 Brushes = 0;
	int32 Frames = 0;
	int32 LowFrames = 0;
	int32 NoFloor = 0;
	FString Where = TEXT("nowhere");

private:
	void CountStride()
	{
		if (FirstFrame != INDEX_NONE)
		{
			StrideFrames = Frames - FirstFrame;
			StrideLow = LowFrames - FirstLow;
			return;
		}
		if (Frames > 1) // A contact that ran before the recording began has no touch-down in it
		{
			FirstFrame = Frames;
			FirstLow = LowFrames;
		}
	}

	TArray<FVector> Run; // X, Y and the time
	int32 FirstFrame = INDEX_NONE;
	int32 FirstLow = 0;
	int32 StrideFrames = 0;
	int32 StrideLow = 0;
};

/**
 * One foot over the time the clips want it on the ground, whether the solver still holds it or not. Drift is taken from
 * where the sole was when that time began, so a foot that loses its hold and slides is measured to the end.
 */
struct FScoreLog
{
	FVector AnchorCm = FVector::ZeroVector;
	double SinceSec = 0.0;
	bool bWas = false;
	int32 Windows = 0;
	int32 OverLimit = 0;
	int32 Frames = 0;
	int32 Held = 0;
	int32 OutOfReach = 0;
	int32 NoFloor = 0;
	double WorstDriftCm = 0.0;
	FVector StoodCm = FVector::ZeroVector; // Where the sole last came down. Judged by its height alone
	bool bWasLow = false;
	double WorstSlideCm = 0.0;
	FString SlideWhere = TEXT("nowhere");
	int32 Steps = 0;
	int32 BeganInAir = 0;
	double WorstHeightCm = 0.0;
	double HeightSum = 0.0;
	bool bOver = false;
	FString Where = TEXT("nowhere");
	FFloorLog Floor;

	void Add(const FMurimHeroFootReport& Foot, double Sec)
	{
		Floor.Add(Foot, Sec);
		if (Foot.bScorePlanted)
		{
			if (!bWas)
			{
				AnchorCm = Foot.SoleCm;
				SinceSec = Sec;
				bOver = false;
				++Windows;
			}
			AddSlide(Foot, Sec);
			++Frames;
			Held += Foot.bHeld ? 1 : 0;
			OutOfReach += Foot.bOutOfReach ? 1 : 0;
			const double Drift = FVector::Dist(Foot.SoleCm, AnchorCm);
			if (Drift > WorstDriftCm)
			{
				WorstDriftCm = Drift;
				Where = FString::Printf(TEXT("%.2f s, %.2f s into the window, %s"), Sec, Sec - SinceSec,
				                        Foot.bHeld         ? TEXT("held")
				                        : Foot.bOutOfReach ? TEXT("out of reach")
				                                           : TEXT("let go"));
			}
			OverLimit += Drift > GMaxDriftCm && !bOver ? 1 : 0;
			bOver |= Drift > GMaxDriftCm;
			if (FMath::IsNaN(Foot.FloorZCm))
			{
				++NoFloor;
			}
			else
			{
				const double Height = Foot.SoleCm.Z - Foot.FloorZCm;
				HeightSum += Height;
				WorstHeightCm = FMath::Abs(Height) > FMath::Abs(WorstHeightCm) ? Height : WorstHeightCm;
			}
		}
		bWas = Foot.bScorePlanted;
	}

private:
	/** Drift without the steps she takes. A foot has stepped only when its sole was clearly off the floor. */
	void AddSlide(const FMurimHeroFootReport& Foot, double Sec)
	{
		const bool bLow = !(Foot.SoleCm.Z - Foot.FloorZCm > GStepClearCm);
		if (!bWas)
		{
			BeganInAir += bLow ? 0 : 1;
			bWasLow = false;
		}
		Steps += bWas && bWasLow && !bLow ? 1 : 0;
		if (bLow && !bWasLow)
		{
			StoodCm = Foot.SoleCm;
		}
		bWasLow = bLow;
		const double Slide = bLow ? FVector::Dist(Foot.SoleCm, StoodCm) : 0.0;
		if (Slide > WorstSlideCm)
		{
			WorstSlideCm = Slide;
			SlideWhere = FString::Printf(TEXT("%.2f s, %.2f s into the window"), Sec, Sec - SinceSec);
		}
	}
};

struct FFootLog
{
	FVector AnchorCm = FVector::ZeroVector;
	bool bWas = false;
	double WorstDriftCm = 0.0;
	double WorstToeInCm = 0.0;
	int32 Strikes = 0;
	int32 PlantedFrames = 0;
};

/** Move by the distance the movement component would sweep. On a start or stop the end velocity is different. */
FMurimVec2 AdvanceBody(const FMurimHeroLocomotionModel& Model, double Dt, FVector& InOutRoot)
{
	const FMurimVec2 Velocity = Model.GetStepVelocity();
	InOutRoot.X += Velocity.X * Dt;
	InOutRoot.Y += Velocity.Y * Dt;
	return Velocity;
}

class FHeroBench
{
public:
	explicit FHeroBench(bool bWithClips = true) : Kit(HeroKit()), Rig(Kit.GetRig()), Model(Config)
	{
		if (bWithClips && &Kit == static_cast<const IHeroKit*>(&DefaultCodeKit()))
		{
			Core.Prepare(Rig, [](EMurimHeroClip, double, TArray<FTransform>&) {});
			Core.Clips = DefaultMeasuredClips();
		}
		else
		{
			if (bWithClips)
			{
				Kit.Fill(Core.Clips);
			}
			Core.Prepare(Rig, [this](EMurimHeroClip Clip, double At, TArray<FTransform>& Out)
			             { Kit.Sample(Clip, At, Out); });
		}
		Model.Reset(0.0);
		bIsHairBone.SetNumZeroed(Rig.Num());
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			bIsHairBone[Bone] = Rig.Names[Bone].ToString().StartsWith(TEXT("hair_")) ? 1 : 0;
		}
	}

	void Step(double Dt)
	{
		FMurimHeroGround Ground;
		Ground.bGrounded = Height <= 1.0e-6;
		const bool bUp = FMath::Cos(FMath::DegreesToRadians(Model.GetMotion().FacingYawDeg)) >= 0.0;
		Ground.bStairs = Floor.IsStairsAt(Root.X);
		Ground.TreadDepthCm = Floor.TreadCm;
		Ground.RiseCm = bUp ? Floor.RiseCm : -Floor.RiseCm;
		const double PreviousUp = Model.GetMotion().VerticalCmPerSec;
		const FMurimHeroMotion& Motion = Model.Step(Dt, Intent, Ground);
		Intent.bJumpPressed = false;
		FMurimVec2 Moved = AdvanceBody(Model, Dt, Root);
		if (const double Speed = FMath::Sqrt(Moved.X * Moved.X + Moved.Y * Moved.Y); Speed > MostCmPerSec)
		{
			const double Kept = MostCmPerSec / Speed;
			Root -= FVector(Moved.X, Moved.Y, 0.0) * (1.0 - Kept) * Dt;
			Moved = FMurimVec2{Moved.X * Kept, Moved.Y * Kept};
		}
		const double FromUp = Motion.bJumpStarted ? Model.GetJumpSpeedCmPerSec() : PreviousUp;
		Height = Motion.bGrounded ? 0.0 : FMath::Max(0.0, Height + 0.5 * (FromUp + Motion.VerticalCmPerSec) * Dt);
		Root.Z = Floor.BodyHeightAt(Root.X) + Height;
		Model.CommitResolved(Moved, Motion.VerticalCmPerSec, Dt);
		if (Height <= 1.0e-6)
		{
			Model.CommitLanding(); // As the movement component does, so a landing shows in its own frame
		}
		Pose(Model.GetMotion(), Dt);
	}

	void Pose(const FMurimHeroMotion& Motion, double Dt)
	{
		FMurimHeroFrame Frame;
		Frame.Motion = Motion;
		// The mesh component turns with the legs and makes her imported forward axis point along them.
		Frame.ComponentToWorld = FTransform(MurimHeroMath::YawQuat(Motion.FacingYawDeg - Rig.ForwardYawDeg), Root);
		Frame.WindCmPerSec2 = Wind;
		Frame.bHop = bHop;
		Frame.Dt = Dt;
		Core.Update(Frame, Stone ? *Stone : static_cast<const IMurimHeroFloor&>(Floor));
		if (Dt > 0.0)
		{
			PushTurnHistory(Core.GetPoser().GetLocal(), Dt);
		}
		Core.Evaluate([this](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { Kit.Sample(Clip, At, Out); });
		Measure(Dt);
	}

	FMurimHeroFootReport Report(int32 Side) const
	{
		FMurimHeroFootReport Foot = Core.ReportFoot(Side);
		FMurimHeroAnimCore::FindFloor(Stone ? *Stone : static_cast<const IMurimHeroFloor&>(Floor), Foot);
		return Foot;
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
		HistoryHead = 0;
		HistoryCount = 0;
	}

	/** The body as it is drawn: joints through the component's own transform. */
	void LogFacing(FFacingLog& Log) const
	{
		const TArray<FTransform>& Pose = Core.GetPoser().GetComponent();
		const FTransform& World = Core.GetInput().ComponentToWorld;
		const double Facing = Model.GetMotion().FacingYawDeg;
		const auto At = [&Pose, &World](int32 Bone) { return World.TransformPosition(Pose[Bone].GetLocation()); };
		Log.AddHips(At(Rig.Legs[0].Thigh), At(Rig.Legs[1].Thigh), Facing);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			if (Core.GetResult().bPlanted[Side])
			{
				Log.AddSole(At(Rig.Legs[Side].Foot), At(Rig.Legs[Side].Ball), Facing);
			}
		}
	}

	/** Steps on while both feet are followed through the time the clips want them down. */
	void Follow(double Seconds, double Dt, FScoreLog (&Logs)[2])
	{
		const int32 Count = FMath::RoundToInt32(Seconds / Dt);
		for (int32 Frame = 0; Frame < Count; ++Frame)
		{
			Step(Dt);
			ClockSec += Dt;
			for (int32 Side = 0; Side < 2; ++Side)
			{
				FMurimHeroFootReport Report = Core.ReportFoot(Side);
				FMurimHeroAnimCore::FindFloor(Floor, Report);
				Logs[Side].Add(Report, ClockSec);
			}
		}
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
	const IMurimHeroFloor* Stone = nullptr; // Another floor than the one built from numbers
	FMurimHeroAnimCore Core;
	FMurimHeroLocomotionModel Model;
	FMurimHeroIntent Intent;
	FVector Root = FVector::ZeroVector;
	FVector Wind = FVector::ZeroVector;
	double Height = 0.0;
	double ClockSec = 0.0;
	bool bHop = false;
	double MostCmPerSec = 1.0e6; // Something in her way lets her go no faster
	FFootLog Feet[2];
	double WorstTurnDegPerSec = 0.0;
	FName WorstBone;
	FFacingLog Hips; // Through turns and pivots too, where the feet may point elsewhere
	double WorstStretchCm = 0.0;
	double WorstKneeBackCm = 0.0;
	int32 Frames = 0;
	int32 Posed = 0; // The first pose has nothing to be compared with
	static constexpr int32 MaxTurnHistory = 8;
	TArray<FQuat> HistoryRing[MaxTurnHistory];
	int32 HistoryHead = 0;
	int32 HistoryCount = 0;
	TArray<uint8> bIsHairBone;

private:
	void PushTurnHistory(const TArray<FTransform>& Before, double Dt)
	{
		const int32 Span = FMath::Clamp(FMath::RoundToInt32(1.0 / (30.0 * Dt)), 1, MaxTurnHistory);
		if (HistoryCount >= Span)
		{
			const int32 Drop = HistoryCount - Span + 1;
			HistoryHead = (HistoryHead + Drop) % MaxTurnHistory;
			HistoryCount -= Drop;
		}
		const int32 WriteIdx = (HistoryHead + HistoryCount) % MaxTurnHistory;
		TArray<FQuat>& Slot = HistoryRing[WriteIdx];
		Slot.SetNumUninitialized(Before.Num(), EAllowShrinking::No);
		for (int32 Bone = 0; Bone < Before.Num(); ++Bone)
		{
			Slot[Bone] = Before[Bone].GetRotation();
		}
		++HistoryCount;
	}

	void Measure(double Dt)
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
		const FTransform& World = Core.GetInput().ComponentToWorld;
		Hips.AddHips(World.TransformPosition(Component[Rig.Legs[0].Thigh].GetLocation()),
		             World.TransformPosition(Component[Rig.Legs[1].Thigh].GetLocation()), Core.GetInput().FacingYawDeg);
		if (Dt > 0.0)
		{
			MeasureTurns(Dt);
		}
		++Posed;
	}

	/** The furthest any joint turns in a thirtieth of a second, so that the limit means the same at every frame rate.
	 */
	void MeasureTurns(double Dt)
	{
		if (HistoryCount <= 0 || Posed < HistoryCount)
		{
			return;
		}
		const TArray<FQuat>& Oldest = HistoryRing[HistoryHead];
		const TArray<FTransform>& Current = Core.GetPoser().GetLocal();
		if (Oldest.Num() < Rig.Num() || Current.Num() < Rig.Num())
		{
			return;
		}
		const double InvWindowSec = 1.0 / (HistoryCount * Dt);
		for (int32 Bone = 1; Bone < Rig.Num(); ++Bone) // The root only makes up for the component
		{
			if (bIsHairBone[Bone])
			{
				continue; // See the hair test
			}
			const double Turn = FMath::RadiansToDegrees(Oldest[Bone].AngularDistance(Current[Bone].GetRotation()));
			const double Speed = Turn * InvWindowSec;
			if (Speed > WorstTurnDegPerSec)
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
                           {TEXT("Jog"), false, false, 3.3, 0.20},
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
			if ((Gait.bWalk && Dt < 0.01) || (!Gait.bWalk && !Gait.bSprint && Dt > 0.02))
			{
				continue;
			}
			FHeroBench Bench;
			Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
			Bench.Run(1.0, Dt);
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

namespace
{
/** The drawn pose against the clip it was made from, on level ground where the clip has nothing to be corrected for. */
struct FClipLog
{
	double WorstHipsCm = 0.0;
	double KneeSquares = 0.0; // Of the leg that carries her
	double WorstKneeDeg = 0.0;
	double WorstHeelDeg = 0.0;
	double WorstJumpDeg = 0.0; // How much further than in the clip a knee bends in one frame of a sixtieth or less
	double Straightest = 180.0;
	double DrawnThen = 0.0;
	int32 Carried = 0;

	static double KneeDeg(const FMurimHeroLeg& Leg, const TArray<FTransform>& Pose)
	{
		const FVector Knee = Pose[Leg.Calf].GetLocation();
		const FVector Thigh = (Knee - Pose[Leg.Thigh].GetLocation()).GetSafeNormal();
		const FVector Calf = (Pose[Leg.Foot].GetLocation() - Knee).GetSafeNormal();
		return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Thigh, Calf), -1.0, 1.0)));
	}

	void Add(const FHeroBench& Bench, double Dt)
	{
		const FMurimHeroScore& Score = Bench.Core.GetInput().Score;
		TArray<FTransform> Local;
		TArray<FTransform> Clip;
		Bench.Kit.Sample(Score.Samples[0].Clip, Score.Samples[0].Time01, Local);
		Bench.Rig.ToComponent(Local, Clip);
		const TArray<FTransform>& Drawn = Bench.Core.GetPoser().GetComponent();
		const int32 Pelvis = Bench.Rig.Pelvis;
		const double Hips = Drawn[Pelvis].GetLocation().Z - Clip[Pelvis].GetLocation().Z;
		WorstHipsCm = FMath::Max(WorstHipsCm, FMath::Abs(Hips));
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroLeg& Leg = Bench.Rig.Legs[Side];
			const double Own = KneeDeg(Leg, Clip);
			const double Now = KneeDeg(Leg, Drawn);
			const double Jump = FMath::Abs(Now - LastNow[Side]) - FMath::Abs(Own - LastOwn[Side]);
			WorstJumpDeg = bKnown ? FMath::Max(WorstJumpDeg, Jump / FMath::Max(1.0, 60.0 * Dt)) : 0.0;
			LastNow[Side] = Now;
			LastOwn[Side] = Own;
			// While it stands alone. As it lands and as it leaves, a frame earlier or later tells more than the pose.
			if (Score.Feet[Side].bPlant && !Score.Feet[1 - Side].bPlant)
			{
				const double Heel = Leg.PrintOf(Drawn[Leg.Foot], FVector::UpVector).PitchDeg -
				                    Leg.PrintOf(Clip[Leg.Foot], FVector::UpVector).PitchDeg;
				WorstHeelDeg = FMath::Max(WorstHeelDeg, FMath::Abs(Heel));
				WorstKneeDeg = FMath::Max(WorstKneeDeg, FMath::Abs(Now - Own));
				KneeSquares += FMath::Square(Now - Own);
				++Carried;
				DrawnThen = Own < Straightest ? Now : DrawnThen;
				Straightest = FMath::Min(Straightest, Own);
			}
		}
		bKnown = true;
	}

private:
	double LastNow[2] = {0.0, 0.0};
	double LastOwn[2] = {0.0, 0.0};
	bool bKnown = false;
};
} // namespace

/**
 * T-ENG-48: on level ground at a steady gait there is nothing to correct, so she is drawn as her clip has her. A walk
 * that rises over a straight leg stays upright, with the heel down for as long as the clip keeps it down.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimAsClipTest, "Murim.Runtime.HeroAnim.DrawnAsTheClip",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimAsClipTest::RunTest(const FString&)
{
	constexpr double SettledSec = 11.0; // What a start leaves of the stride's trim has faded by then
	const FCodeKit Upright(90.0, 19.0, true);
	const IHeroKit* const Usual = GHeroKit;
	for (const IHeroKit* const Kit : {static_cast<const IHeroKit*>(&Upright), Usual})
	{
		TGuardValue<const IHeroKit*> Guard(GHeroKit, Kit);
		for (const FGaitRow& Gait : GGaits)
		{
			if (Gait.bSprint || (Kit == &Upright && !Gait.bWalk))
			{
				continue;
			}
			for (const double Dt : GTimeSteps)
			{
				FHeroBench Bench;
				Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
				Bench.Run(SettledSec, Dt);
				FClipLog Log;
				for (int32 Frame = 0; Frame * Dt < 4.0; ++Frame)
				{
					Bench.Step(Dt);
					Log.Add(Bench, Dt);
				}
				const FString What =
				    FString::Printf(TEXT("%s, %s at %.0f fps"), Gait.Name,
				                    Kit == &Upright ? TEXT("upright") : TEXT("the usual clips"), 1.0 / Dt);
				const double Knee = FMath::Sqrt(Log.KneeSquares / FMath::Max(1, Log.Carried));
				AddInfo(FString::Printf(TEXT("%s: hips %.2f cm off the clip at most, the knee that carries her %.1f "
				                             "degrees on average and %.1f at most, its heel %.1f, straightest %.1f "
				                             "drawn as %.1f, a jump of %.1f degrees more than the clip's"),
				                        *What, Log.WorstHipsCm, Knee, Log.WorstKneeDeg, Log.WorstHeelDeg,
				                        Log.Straightest, Log.DrawnThen, Log.WorstJumpDeg));
				TestTrue(What + TEXT(": there was a leg to judge"), Log.Carried > 20);
				TestTrue(What + TEXT(": the hips stay within 1 cm of the clip"), Log.WorstHipsCm <= 1.0);
				// A jog stands for a fifth of a second on a leg that bends and stretches all the while.
				const double Loose = Gait.bWalk ? 1.0 : 2.5;
				TestTrue(What + TEXT(": the knee that carries her bends as in the clip"),
				         Knee <= 2.0 * Loose && Log.WorstKneeDeg <= 5.0 * Loose);
				TestTrue(What + TEXT(": its heel is as high as in the clip"), Log.WorstHeelDeg <= 2.5 * Loose);
				TestTrue(What + TEXT(": no knee jumps"), Log.WorstJumpDeg <= 10.0);
			}
		}
	}
	return true;
}

namespace
{
/** Where the hips are drawn at their lowest over this time, in cm over the ground she is on. */
double LowestHips(FHeroBench& Bench, double Seconds, double Dt)
{
	double Lowest = UE_BIG_NUMBER;
	for (int32 Frame = 0; Frame * Dt < Seconds; ++Frame)
	{
		Bench.Step(Dt);
		Lowest = FMath::Min(Lowest, Bench.Core.GetPoser().GetComponent()[Bench.Rig.Pelvis].GetLocation().Z);
	}
	return Lowest;
}
} // namespace

/**
 * T-ENG-48: she goes round a corner upright, in short steps, whenever in her stride it comes. A foot that is held while
 * the body goes away from it would draw her down into a lunge. The same as she slows to a walk or stops from one.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimUprightTurnTest, "Murim.Runtime.HeroAnim.UprightInTurns",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimUprightTurnTest::RunTest(const FString&)
{
	constexpr double StopsToo = 1000.0;
	const FCodeKit Upright(90.0, 19.0, true);
	const IHeroKit* const Usual = GHeroKit;
	TGuardValue<const IHeroKit*> Guard(GHeroKit, Usual ? Usual : &Upright);
	for (int32 Gait = 0; Gait < (Usual ? 2 : 1); ++Gait) // The jog pivots on clips of its own
	{
		const FGaitRow& Row = GGaits[Gait];
		for (const double Dt : GTimeSteps)
		{
			FHeroBench Steady;
			Steady.Go(0.0, Row.bSprint, Row.bWalk);
			Steady.Run(11.0, Dt);
			const double Level = LowestHips(Steady, 2.2, Dt);
			for (const double Turn : {45.0, 90.0, -90.0, 135.0, 180.0, StopsToo})
			{
				double Lowest = UE_BIG_NUMBER;
				double Drift = 0.0;
				for (int32 Run = 0; Run < 10 && (Turn != StopsToo || Row.bWalk); ++Run)
				{
					FHeroBench Bench;
					Bench.Go(0.0, Row.bSprint, Row.bWalk);
					Bench.Run(3.0 + Run * 0.1 / Row.StepsPerSec * 2.0, Dt);
					Bench.ClearLog();
					Turn == StopsToo ? Bench.Halt() : Bench.Go(Turn, Row.bSprint, Row.bWalk);
					Lowest = FMath::Min(Lowest, LowestHips(Bench, 1.6, Dt));
					Drift = FMath::Max(Drift, Bench.Drift());
				}
				if (Lowest > 1000.0)
				{
					continue;
				}
				const FString What = FString::Printf(
				    TEXT("%s, %s at %.0f fps"), Row.Name,
				    Turn == StopsToo ? TEXT("a stop") : *FString::Printf(TEXT("a turn of %.0f"), Turn), 1.0 / Dt);
				AddInfo(FString::Printf(TEXT("%s: hips down to %.1f cm, %.1f in the steady gait, drift %.2f cm"), *What,
				                        Lowest, Level, Drift));
				TestTrue(What + TEXT(": she stays upright"), Lowest >= Level - GMaxTurnDropCm);
				TestTrue(What + TEXT(": a planted foot stays within 3 cm"), Drift <= GMaxDriftCm);
			}
		}
	}
	return true;
}

namespace
{
/** One foot in the air, from where it left the ground to where it came down. */
struct FSwingLog
{
	struct FMoment
	{
		FVector SoleCm;
		double OverCm; // Over the slab it is above just then
	};

	void Add(const FHeroBench& Bench, int32 Side)
	{
		const FVector Sole = Bench.Core.ReportFoot(Side).SoleCm;
		if (!Bench.Core.GetInput().Goals[Side].bPlanted)
		{
			Moments.Add(FMoment{Sole, Sole.Z - Bench.Floor.HeightAt(Sole.X)});
			return;
		}
		for (int32 Index = 0; Index < Moments.Num(); ++Index)
		{
			const FMoment& Now = Moments[Index];
			const double ToGo = FVector::Dist2D(Now.SoleCm, Sole);
			const bool bAway = ToGo > 4.0 && FVector::Dist2D(Now.SoleCm, LeftCm) > 8.0;
			LowestCm = bAway ? FMath::Min(LowestCm, Now.OverCm) : LowestCm;
		}
		Moments.Reset();
		LeftCm = Sole;
	}

	double LowestCm = UE_BIG_NUMBER;

private:
	TArray<FMoment> Moments;
	FVector LeftCm = FVector::ZeroVector;
};
} // namespace

/**
 * T-ENG-48: slabs that lie a centimetre higher or lower than the one before change nothing in how she walks. The foot
 * in the air stays clear of the slab it is over until the last few centimetres, and the leg that carries her is as
 * straight as in the clip, from her second stride on.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimSlabTest, "Murim.Runtime.HeroAnim.OverUnevenSlabs",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimSlabTest::RunTest(const FString&)
{
	const FCodeKit Upright(90.0, 19.0, true);
	TGuardValue<const IHeroKit*> Guard(GHeroKit, GHeroKit ? GHeroKit : &Upright);
	const FGaitRow& Walk = GGaits[0];
	for (const FVector2D& Slabs : {FVector2D(0.0, 0.0), FVector2D(0.5, 0.0), FVector2D(0.0, 0.7), FVector2D(0.0, 1.2),
	                               FVector2D(0.0, -0.7), FVector2D(0.0, -1.2)})
	{
		for (const double Dt : GTimeSteps)
		{
			FHeroBench Bench;
			Bench.Floor.PavingCm = Slabs.X;
			Bench.Floor.FallCm = Slabs.Y;
			Bench.Go(0.0, Walk.bSprint, Walk.bWalk);
			Bench.Run(1.5, Dt);
			Bench.ClearLog();
			FSwingLog Swings[2];
			FClipLog Clip;
			for (int32 Frame = 0; Frame * Dt < 7.0; ++Frame)
			{
				Bench.Step(Dt);
				Clip.Add(Bench, Dt);
				Swings[0].Add(Bench, 0);
				Swings[1].Add(Bench, 1);
			}
			const double Lowest = FMath::Min(Swings[0].LowestCm, Swings[1].LowestCm);
			const double Knee = FMath::Sqrt(Clip.KneeSquares / FMath::Max(1, Clip.Carried));
			const FString What = FString::Printf(TEXT("Slabs %.1f cm up and down, %.1f cm lower each, at %.0f fps"),
			                                     Slabs.X, Slabs.Y, 1.0 / Dt);
			AddInfo(FString::Printf(TEXT("%s: a foot in the air %.2f cm over its slab at least, the knee that carries "
			                             "her %.1f degrees off the clip on average and %.1f at most, drift %.2f cm"),
			                        *What, Lowest, Knee, Clip.WorstKneeDeg, Bench.Drift()));
			TestTrue(What + TEXT(": there were steps to judge"), Lowest < 100.0 && Clip.Carried > 20);
			TestTrue(What + TEXT(": the foot in the air stays clear"), Lowest >= 2.4);
			TestTrue(What + TEXT(": the leg that carries her is as straight as in the clip"), Knee <= 5.0);
			TestTrue(What + TEXT(": a planted foot stays within 3 cm"), Bench.Drift() <= GMaxDriftCm);
		}
	}
	return true;
}

/**
 * T-ENG-48: on a slope she walks and jogs as upright as on the flat, up and down. The knee that carries her bends
 * little more, and the hips keep their height over the ground under her.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimSlopeTest, "Murim.Runtime.HeroAnim.UprightOnSlopes",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimSlopeTest::RunTest(const FString&)
{
	const FCodeKit Upright(90.0, 19.0, true);
	TGuardValue<const IHeroKit*> Guard(GHeroKit, GHeroKit ? GHeroKit : &Upright);
	const double MostDropCm[] = {3.0, 2.5};
	for (int32 Gait = 0; Gait < 2; ++Gait)
	{
		const FGaitRow& Row = GGaits[Gait];
		for (const double Dt : GTimeSteps)
		{
			double Level = 0.0;
			double Flat = 0.0;
			for (const double SlopeDeg : {0.0, 5.0, 10.0, 15.0, -5.0, -10.0, -15.0})
			{
				FHeroBench Bench;
				Bench.Floor.SlopeRise = FMath::Tan(FMath::DegreesToRadians(FMath::Abs(SlopeDeg)));
				Bench.Floor.LengthCm = 8000.0;
				Bench.Root.X = SlopeDeg < 0.0 ? 7000.0 : 300.0;
				Bench.Model.Reset(SlopeDeg < 0.0 ? 180.0 : 0.0);
				Bench.Go(SlopeDeg < 0.0 ? 180.0 : 0.0, Row.bSprint, Row.bWalk);
				Bench.Run(4.0, Dt);
				Bench.ClearLog();
				double Lowest = UE_BIG_NUMBER;
				double KneeSum = 0.0;
				int32 Alone = 0;
				for (int32 Frame = 0; Frame * Dt < 4.0; ++Frame)
				{
					Lowest = FMath::Min(Lowest, LowestHips(Bench, 0.5 * Dt, Dt));
					const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
					for (int32 Side = 0; Side < 2; ++Side)
					{
						const bool bAlone = Bench.Core.GetInput().Goals[Side].bPlanted &&
						                    !Bench.Core.GetInput().Goals[1 - Side].bPlanted;
						KneeSum += bAlone ? FClipLog::KneeDeg(Bench.Rig.Legs[Side], Pose) : 0.0;
						Alone += bAlone ? 1 : 0;
					}
				}
				Level = SlopeDeg == 0.0 ? Lowest : Level;
				const double Knee = KneeSum / FMath::Max(1, Alone);
				Flat = SlopeDeg == 0.0 ? Knee : Flat;
				const FString What =
				    FString::Printf(TEXT("%s, %.0f degrees at %.0f fps"), Row.Name, SlopeDeg, 1.0 / Dt);
				AddInfo(FString::Printf(TEXT("%s: hips down to %.1f cm, %.1f on the flat, the knee that carries "
				                             "her bends by %.0f degrees on average, %.0f on the flat, drift %.2f cm"),
				                        *What, Lowest, Level, Knee, Flat, Bench.Drift()));
				TestTrue(What + TEXT(": she stays upright"), Lowest >= Level - MostDropCm[Gait]);
				TestTrue(What + TEXT(": her knee bends little more than on the flat"), Knee <= Flat + 12.0);
				TestTrue(What + TEXT(": a planted foot stays within 3 cm"), Bench.Drift() <= GMaxDriftCm);
			}
		}
	}
	return true;
}

namespace
{
/** The feet, the trunk and the pace of the clip through one turn at a walk, all seen the way she faces. */
struct FTurnLog
{
	double WidestCm = 0.0;     // Between the ankles, to the side, with both feet down
	double CrossedCm = -100.0; // How far a foot passes the other on the wrong side of it
	double Hurry = 0.0;        // Of the clip against its own pace
	double HeadDeg = 0.0;      // Ahead of her facing
	double HeadPastDeg = 0.0;  // The way she turns to
	double ChestDeg = 0.0;
	double LastTime01 = -1.0;

	static double YawAcross(const FVector& Left, const FVector& Right)
	{
		return FMath::RadiansToDegrees(FMath::Atan2(-(Right.X - Left.X), Right.Y - Left.Y));
	}

	void Add(const FHeroBench& Bench, double Sec, double Dt)
	{
		const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
		const FQuat Ahead = MurimHeroMath::YawQuat(-Bench.Rig.ForwardYawDeg);
		const auto At = [&Pose, &Ahead](int32 Bone) { return Ahead.RotateVector(Pose[Bone].GetLocation()); };
		const FMurimHeroFootGoal(&Goals)[2] = Bench.Core.GetInput().Goals;
		const FVector Gap = At(Bench.Rig.Legs[1].Foot) - At(Bench.Rig.Legs[0].Foot);
		if (Goals[0].bPlanted && Goals[1].bPlanted)
		{
			WidestCm = FMath::Max(WidestCm, FMath::Abs(Gap.Y));
		}
		else if (FMath::Abs(Gap.X) < 12.0)
		{
			CrossedCm = FMath::Max(CrossedCm, -Gap.Y);
		}
		const double Time01 = Bench.Core.GetInput().Score.Samples[0].Time01;
		if (LastTime01 >= 0.0)
		{
			const double Went = FMath::Frac(Time01 - LastTime01 + 0.25) - 0.25;
			Hurry = FMath::Max(Hurry, Went / Dt * 2.0 / GGaits[0].StepsPerSec);
		}
		LastTime01 = Time01;
		if (Sec > 0.15 && Sec < 0.25)
		{
			const FQuat Turn =
			    Pose[Bench.Rig.Head].GetRotation() * Bench.Rig.RefComponent[Bench.Rig.Head].GetRotation().Inverse();
			HeadDeg = MurimHeroMath::YawOf(Turn.RotateVector(FVector::ForwardVector));
			const double LeftDeg = Bench.Core.GetInput().TurnLeftDeg;
			HeadPastDeg = FMath::Max(HeadPastDeg, FMath::Sign(LeftDeg) * (HeadDeg - LeftDeg));
			ChestDeg = YawAcross(At(Bench.Rig.UpperArms[0]), At(Bench.Rig.UpperArms[1]));
		}
	}
};
} // namespace

/**
 * T-ENG-48: at a walk she turns in steps. Head and shoulders go first, the second foot comes round on its own side of
 * the first one and under her hips, and the clip never runs so fast that arms and legs scurry.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimTurnStepsTest, "Murim.Runtime.HeroAnim.TurnsInSteps",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimTurnStepsTest::RunTest(const FString&)
{
	const FCodeKit Upright(90.0, 19.0, true);
	TGuardValue<const IHeroKit*> Guard(GHeroKit, GHeroKit ? GHeroKit : &Upright);
	const FGaitRow& Walk = GGaits[0];
	for (const double Dt : GTimeSteps)
	{
		for (const double Turn : {90.0, -90.0, 180.0})
		{
			FTurnLog Worst;
			Worst.HeadDeg = Worst.ChestDeg = 180.0;
			for (int32 Run = 0; Run < 10; ++Run)
			{
				FHeroBench Bench;
				Bench.Go(0.0, Walk.bSprint, Walk.bWalk);
				Bench.Run(3.0 + Run * 0.2 / Walk.StepsPerSec, Dt);
				Bench.Go(Turn, Walk.bSprint, Walk.bWalk);
				FTurnLog Log;
				for (int32 Frame = 1; Frame * Dt < 1.6; ++Frame)
				{
					Bench.Step(Dt);
					Log.Add(Bench, Frame * Dt, Dt);
				}
				Worst.WidestCm = FMath::Max(Worst.WidestCm, Log.WidestCm);
				Worst.CrossedCm = FMath::Max(Worst.CrossedCm, Log.CrossedCm);
				Worst.Hurry = FMath::Max(Worst.Hurry, Log.Hurry);
				Worst.HeadDeg = FMath::Min(Worst.HeadDeg, FMath::Sign(Turn) * Log.HeadDeg);
				Worst.ChestDeg = FMath::Min(Worst.ChestDeg, FMath::Sign(Turn) * Log.ChestDeg);
				Worst.HeadPastDeg = FMath::Max(Worst.HeadPastDeg, Log.HeadPastDeg);
			}
			const FString What = FString::Printf(TEXT("A turn of %.0f at %.0f fps"), Turn, 1.0 / Dt);
			AddInfo(FString::Printf(TEXT("%s: feet %.1f cm apart to the side, one %.1f cm past the other's line, the "
			                             "clip at %.2f of its pace, head %.0f and shoulders %.0f degrees ahead, the "
			                             "head %.1f past the way she turns to"),
			                        *What, Worst.WidestCm, Worst.CrossedCm, Worst.Hurry, Worst.HeadDeg, Worst.ChestDeg,
			                        Worst.HeadPastDeg));
			// She walks with her ankles 16 cm apart, on the clips that stand in here 20.
			TestTrue(What + TEXT(": no straddle"), Worst.WidestCm <= 37.0);
			TestTrue(What + TEXT(": a foot passes on its own side"), Worst.CrossedCm <= 12.0);
			TestTrue(What + TEXT(": she does not scurry"), Worst.Hurry <= 1.8);
			// Late in a quarter turn there is no more left than this.
			TestTrue(What + TEXT(": the head goes first"), Worst.HeadDeg >= (FMath::Abs(Turn) > 90.0 ? 25.0 : 20.0));
			TestTrue(What + TEXT(": and stops where she turns to"), Worst.HeadPastDeg <= 3.0);
			TestTrue(What + TEXT(": and the shoulders with it"), Worst.ChestDeg >= 10.0);
		}
	}
	return true;
}

/**
 * T-ENG-48: from a walk to a jog and back the legs answer at once, but trunk and arms take a third of a second. Back in
 * the walk she takes short steps and no last long one, and as she stops the second foot leaves heel first.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimGaitChangeTest, "Murim.Runtime.HeroAnim.InAndOutOfAWalk",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimGaitChangeTest::RunTest(const FString&)
{
	const FCodeKit Upright(90.0, 19.0, true);
	TGuardValue<const IHeroKit*> Guard(GHeroKit, GHeroKit ? GHeroKit : &Upright);
	const auto UpperWalk = [](const FMurimHeroScore& Score)
	{
		double Share = 0.0;
		for (int32 Index = 0; Index < Score.SampleCount; ++Index)
		{
			Share += Score.Samples[Index].Clip == EMurimHeroClip::Walk ? Score.Samples[Index].UpperWeight : 0.0;
		}
		return Share;
	};
	for (const double Dt : GTimeSteps)
	{
		FHeroBench Steady;
		Steady.Go(0.0, false, false);
		Steady.Run(6.0, Dt);
		const double JogLow = LowestHips(Steady, 1.4, Dt);
		double Quickest = 10.0;
		double Slowest = 0.0;
		double Lowest = UE_BIG_NUMBER;
		double LongestCm = 0.0;
		double LeastPeelDeg = 90.0;
		int32 Closings = 0;
		for (int32 Run = 0; Run < 10; ++Run)
		{
			FHeroBench Bench;
			Bench.Go(0.0, false, true);
			Bench.Run(1.5 + 0.053 * Run, Dt);
			for (const bool bWalk : {false, true})
			{
				Bench.Go(0.0, false, bWalk);
				double Share = 0.0;
				double Took = 0.0;
				for (int32 Frame = 0; Frame * Dt < 1.4; ++Frame)
				{
					Bench.Step(Dt);
					const double Walks = UpperWalk(Bench.Core.GetInput().Score);
					Share = bWalk ? Walks : 1.0 - Walks;
					Took += Share > 0.05 && Share < 0.95 ? Dt : 0.0;
					if (bWalk && Frame * Dt > 0.1)
					{
						const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
						Lowest = FMath::Min(Lowest, Pose[Bench.Rig.Pelvis].GetLocation().Z);
						LongestCm = FMath::Max(LongestCm, FVector::Dist2D(Pose[Bench.Rig.Legs[0].Foot].GetLocation(),
						                                                  Pose[Bench.Rig.Legs[1].Foot].GetLocation()));
					}
				}
				Quickest = FMath::Min(Quickest, Took);
				Slowest = FMath::Max(Slowest, Took);
				TestTrue(TEXT("The trunk ends in the other gait"), Share > 0.99);
			}
			// And a stop. A foot that stood takes the last step.
			Bench.Halt();
			Bench.Run(0.2, Dt);
			bool bStood[2] = {Bench.Core.GetInput().Goals[0].bPlanted, Bench.Core.GetInput().Goals[1].bPlanted};
			bool bPeels[2] = {false, false};
			for (int32 Frame = 0; Frame * Dt < 0.8; ++Frame)
			{
				Bench.Step(Dt);
				for (int32 Side = 0; Side < 2; ++Side)
				{
					const FMurimHeroFootGoal& Goal = Bench.Core.GetInput().Goals[Side];
					bPeels[Side] |= bStood[Side] && !Goal.bPlanted;
					if (bPeels[Side] && Goal.LiftCm > 0.8)
					{
						LeastPeelDeg = FMath::Min(LeastPeelDeg, -Bench.Core.GetResult().Prints[Side].PitchDeg);
						bPeels[Side] = false;
						++Closings;
					}
					bStood[Side] = Goal.bPlanted;
				}
			}
		}
		const FString What = FString::Printf(TEXT("At %.0f fps"), 1.0 / Dt);
		AddInfo(
		    FString::Printf(TEXT("%s: the trunk changes gait in %.2f to %.2f s, back in the walk the hips come down "
		                         "to %.1f cm (%.1f in the jog) and the ankles %.0f cm apart, %d closing steps with "
		                         "the heel up by %.0f degrees at least"),
		                    *What, Quickest, Slowest, Lowest, JogLow, LongestCm, Closings, LeastPeelDeg));
		TestTrue(What + TEXT(": the trunk takes 0.3 to 0.4 s"), Quickest >= 0.28 && Slowest <= 0.45);
		TestTrue(What + TEXT(": no sinking step back into the walk"), Lowest >= JogLow - 1.5);
		TestTrue(What + TEXT(": and no overlong one"), LongestCm <= 90.0);
		TestTrue(What + TEXT(": the closing foot leaves heel first"), Closings > 0 && LeastPeelDeg >= 5.0);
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
	for (int32 GroundIdx = 0; GroundIdx < UE_ARRAY_COUNT(Grounds); ++GroundIdx)
	{
		const FGroundRow& Ground = Grounds[GroundIdx];
		const bool bBoundaryGround = GroundIdx == 0 || GroundIdx == 2 || GroundIdx == 3;
		const int32 BoundaryIdx = GroundIdx == 0 ? 0 : (GroundIdx == 2 ? 1 : 2);
		for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(GGaits); ++GaitIdx)
		{
			const FGaitRow& Gait = GGaits[GaitIdx];
			for (const double Dt : GTimeSteps)
			{
				const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
				if (!bCanonicalDt &&
				    (!bBoundaryGround || GaitIdx != (BoundaryIdx + (Dt > 0.02 ? 0 : 1)) % UE_ARRAY_COUNT(GGaits)))
				{
					continue;
				}
				for (const bool bUp : {true, false})
				{
					if (!bCanonicalDt && ((Dt > 0.02) ? !bUp : bUp))
					{
						continue;
					}
					if (bCanonicalDt && GroundIdx != 3 && (bUp != ((GroundIdx + GaitIdx) % 2 == 0)))
					{
						continue;
					}
					FHeroBench Bench;
					Bench.Floor.SlopeRise = Ground.SlopeRise;
					Bench.Floor.TreadCm = Ground.TreadCm;
					Bench.Floor.RiseCm = Ground.RiseCm;
					Bench.Floor.LengthCm = 4000.0;
					Bench.Root.X = bUp ? -200.0 : 4200.0;
					Bench.Model.Reset(bUp ? 0.0 : 180.0);
					Bench.Go(bUp ? 0.0 : 180.0, Gait.bSprint, Gait.bWalk);
					Bench.Run(2.0, Dt);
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
	const double TurnAngles[] = {90.0, -90.0, 180.0};
	for (const double Dt : GTimeSteps)
	{
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		const int32 DtShift = Dt > 0.02 ? 0 : 1;
		for (int32 TurnIdx = 0; TurnIdx < UE_ARRAY_COUNT(TurnAngles); ++TurnIdx)
		{
			const double Turn = TurnAngles[TurnIdx];
			for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(GGaits); ++GaitIdx)
			{
				if (bCanonicalDt)
				{
					if (TurnIdx == (GaitIdx + 2) % UE_ARRAY_COUNT(TurnAngles))
					{
						continue;
					}
				}
				else if (TurnIdx != (GaitIdx + DtShift) % UE_ARRAY_COUNT(TurnAngles))
				{
					continue;
				}
				const FGaitRow& Gait = GGaits[GaitIdx];
				FHeroBench Bench;
				double Yaw = 0.0;
				Bench.Go(Yaw, Gait.bSprint, Gait.bWalk);
				Bench.Run(0.8, Dt);
				for (int32 Leg = 0; Leg < 3; ++Leg)
				{
					Yaw += Turn;
					Bench.Go(Yaw, Gait.bSprint, Gait.bWalk);
					Bench.Run(1.17, Dt);
				}
				const FString What = FString::Printf(TEXT("%s turning %.0f at %.0f fps"), Gait.Name, Turn, 1.0 / Dt);
				CheckContact(*this, Bench, What, Gait.MinPlanted * 0.6);
				AddInfo(
				    FString::Printf(TEXT("%s: hips at most %.0f degrees off her facing"), *What, Bench.Hips.WorstHips));
				TestTrue(What + TEXT(": the hips turn with her and never spin round"),
				         Bench.Hips.WorstHips < GMaxHipsOffDeg);
			}
		}
		FHeroBench Bench;
		const int32 SwitchRounds = bCanonicalDt ? 2 : 1;
		for (int32 Round = 0; Round < SwitchRounds; ++Round)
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

namespace
{
/** The kit under test with every clip turned a quarter round its root, as a bad import once left them. */
class FTurnedKit final : public IHeroKit
{
public:
	/** Turns every clip, or only the one that is named. */
	explicit FTurnedKit(const IHeroKit& InKit, EMurimHeroClip InOnly = EMurimHeroClip::Count) : Kit(InKit), Only(InOnly)
	{
	}
	virtual const FMurimHeroRig& GetRig() const override
	{
		return Kit.GetRig();
	}
	virtual void Fill(FMurimHeroClipSet& Out) const override
	{
		Kit.Fill(Out);
	}
	virtual void Sample(EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal) const override
	{
		Kit.Sample(Clip, Time01, OutLocal);
		if (Only == EMurimHeroClip::Count || Only == Clip)
		{
			OutLocal[0] *= FTransform(MurimHeroMath::YawQuat(90.0));
		}
	}

private:
	const IHeroKit& Kit;
	EMurimHeroClip Only;
};

/** Every joint where it should be and every joint's axes turned, as a clip import without the mesh's own switches. */
class FTornKit final : public IHeroKit
{
public:
	explicit FTornKit(const IHeroKit& InKit) : Kit(InKit) {}
	virtual const FMurimHeroRig& GetRig() const override
	{
		return Kit.GetRig();
	}
	virtual void Fill(FMurimHeroClipSet& Out) const override
	{
		Kit.Fill(Out);
	}
	virtual void Sample(EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal) const override
	{
		Kit.Sample(Clip, Time01, OutLocal);
		TArray<FTransform> Component;
		GetRig().ToComponent(OutLocal, Component);
		const FQuat Slip(FVector(-1.0, 1.0, -1.0).GetSafeNormal(), UE_DOUBLE_PI * 2.0 / 3.0);
		for (int32 Bone = 1; Bone < Component.Num(); ++Bone)
		{
			Component[Bone].SetRotation(Component[Bone].GetRotation() * Slip);
		}
		for (int32 Bone = 1; Bone < Component.Num(); ++Bone)
		{
			OutLocal[Bone] = Component[Bone].GetRelativeTransform(Component[GetRig().Parents[Bone]]);
		}
	}

private:
	const IHeroKit& Kit;
};
} // namespace

/** T-ENG-47: the drawn hips and feet point where the movement model faces, standing and at each gait. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimFacingTest, "Murim.Runtime.HeroAnim.Facing", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimFacingTest::RunTest(const FString&)
{
	constexpr double Dt = 1.0 / 60.0;
	for (const double Yaw : {0.0, 73.0, -160.0})
	{
		const auto Check = [this, Yaw](FHeroBench& Bench, const TCHAR* Doing)
		{
			FFacingLog Log;
			for (int32 Frame = 0; Frame < 120; ++Frame)
			{
				Bench.Step(Dt);
				Bench.LogFacing(Log);
			}
			AddInfo(FString::Printf(TEXT("%s toward %.0f: %s"), Doing, Yaw, *Log.ToText()));
			TestTrue(FString::Printf(TEXT("%s toward %.0f: hips and feet point the way she faces"), Doing, Yaw),
			         Log.IsAhead());
		};
		FHeroBench Standing;
		Standing.Model.Reset(Yaw);
		Check(Standing, TEXT("Standing"));
		for (const FGaitRow& Gait : GGaits)
		{
			FHeroBench Bench;
			Bench.Model.Reset(Yaw);
			Bench.Go(Yaw, Gait.bSprint, Gait.bWalk);
			Bench.Run(1.0, Dt);
			Check(Bench, Gait.Name);
		}
	}

	// The check itself has to fail for clips turned on their root, and the loader has to refuse them.
	AddExpectedMessagePlain(TEXT("It is not used."), ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains,
	                        0);
	const FTurnedKit Turned(HeroKit());
	const FMurimHeroRig& Rig = Turned.GetRig();
	TArray<FTransform> Local = Rig.RefLocal;
	TArray<FTransform> Pose;
	Turned.Sample(EMurimHeroClip::Walk, 0.1, Local);
	Rig.ToComponent(Local, Pose);
	FFacingLog Log;
	Log.AddHips(Pose[Rig.Legs[0].Thigh].GetLocation(), Pose[Rig.Legs[1].Thigh].GetLocation(), Rig.ForwardYawDeg);
	Log.AddSole(Pose[Rig.Legs[0].Foot].GetLocation(), Pose[Rig.Legs[0].Ball].GetLocation(), Rig.ForwardYawDeg);
	AddInfo(FString::Printf(TEXT("Clips turned on their root: %s"), *Log.ToText()));
	TestFalse(TEXT("The check fails for a body turned a quarter round"), Log.IsAhead());
	const FTornKit Torn(HeroKit());
	for (const IHeroKit* Kit : {static_cast<const IHeroKit*>(&Turned), static_cast<const IHeroKit*>(&Torn)})
	{
		FMurimHeroClipSet Clips;
		Kit->Fill(Clips);
		Clips.Measure(Rig,
		              [Kit](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { Kit->Sample(Clip, At, Out); });
		for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
		{
			TestFalse(FString::Printf(TEXT("%s is refused when it is %s"),
			                          FMurimHeroClipSet::NameOf(static_cast<EMurimHeroClip>(Index)),
			                          Kit == &Torn ? TEXT("torn") : TEXT("turned")),
			          Clips.bLoaded[Index]);
		}
		TestEqual(TEXT("None of them counts as in use"), Clips.CountInUse(), 0);
	}

	// One bad clip among good ones: it is counted out and named, however rarely she would play it.
	const FTurnedKit OneBad(HeroKit(), EMurimHeroClip::Land);
	FMurimHeroClipSet Good;
	HeroKit().Fill(Good);
	const int32 Found = Good.CountInUse();
	OneBad.Fill(Good);
	Good.Measure(Rig,
	             [&OneBad](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { OneBad.Sample(Clip, At, Out); });
	TestEqual(TEXT("One refused clip is one clip fewer in use"), Good.CountInUse(), Found - 1);
	TArray<FString> Unused;
	Good.ListUnused(Unused);
	TestEqual(TEXT("Clips in use and clips done without add up"), Good.CountInUse() + Unused.Num(),
	          GMurimHeroClipCount);
	TestTrue(TEXT("The refused clip is named with its reason"),
	         Unused.ContainsByPredicate([](const FString& Line)
	                                    { return Line.StartsWith(TEXT("Land was refused: it begins facing")); }));
	return true;
}

namespace
{
/** The most early steps one foot may take. Zero where the ground and the way she goes give her no reason for any. */
void CheckScore(FAutomationTestBase& Test, const FScoreLog (&Logs)[2], const FString& What, int32 MostSteps = 0)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FScoreLog& Log = Logs[Side];
		const FString Foot = What + (Side == 0 ? TEXT(", left") : TEXT(", right"));
		const int32 Floored = FMath::Max(1, Log.Frames - Log.NoFloor);
		Test.AddInfo(FString::Printf(
		    TEXT("%s: held %.1f%% of the score, out of reach %d of %d frames, drift %.2f cm (%s), "
		         "over the limit in %d of %d windows, height mean %.2f worst %.2f cm, no floor %d, slide %.2f cm (%s), "
		         "steps %d, began in the air %d"),
		    *Foot, 100.0 * Log.Held / FMath::Max(1, Log.Frames), Log.OutOfReach, Log.Frames, Log.WorstDriftCm,
		    *Log.Where, Log.OverLimit, Log.Windows, Log.HeightSum / Floored, Log.WorstHeightCm, Log.NoFloor,
		    Log.WorstSlideCm, *Log.SlideWhere, Log.Steps, Log.BeganInAir));
		Test.TestTrue(Foot + TEXT(": the score plants it often enough to say anything"), Log.Windows >= 2);
		Test.TestTrue(Foot + TEXT(": it never slides more than 3 cm on the ground, held or not"),
		              Log.WorstSlideCm <= GMaxDriftCm);
		Test.TestTrue(Foot + TEXT(": it lifts early no more often than it has to"), Log.Steps <= MostSteps);
		if (MostSteps == 0)
		{
			Test.TestTrue(Foot + TEXT(": it stays within 3 cm for as long as the score wants it down"),
			              Log.WorstDriftCm <= GMaxDriftCm);
		}
		Test.TestTrue(Foot + TEXT(": the solver really holds it for most of that time"),
		              Log.Held >= (MostSteps == 0 ? GLeastHeldShare : GLeastHeldTurning) * Log.Frames);
		Test.TestEqual(Foot + TEXT(": it is down when the score says so"), Log.BeganInAir, 0);
		Test.TestEqual(Foot + TEXT(": there is a floor under it"), Log.NoFloor, 0);
	}
}

/** The clip that plays once a gait is steady. */
EMurimHeroClip SteadyClip(const FGaitRow& Gait, bool bStairs, bool bUp)
{
	if (!bStairs)
	{
		return Gait.bWalk ? EMurimHeroClip::Walk : Gait.bSprint ? EMurimHeroClip::Sprint : EMurimHeroClip::Jog;
	}
	if (bUp)
	{
		return Gait.bWalk     ? EMurimHeroClip::StairUpWalk
		       : Gait.bSprint ? EMurimHeroClip::StairUpSprint
		                      : EMurimHeroClip::StairUpJog;
	}
	return Gait.bWalk     ? EMurimHeroClip::StairDownWalk
	       : Gait.bSprint ? EMurimHeroClip::StairDownSprint
	                      : EMurimHeroClip::StairDownJog;
}

/** The share of a clip that both the data and the eye expect a foot on the ground. */
double PlantedShare(const FMurimHeroClipFact& Fact, int32 Side)
{
	double Share = 0.0;
	for (const FMurimHeroWindow& Window : Fact.Planted[Side])
	{
		Share += Window.End - Window.Start;
	}
	return Share;
}

/** The rules of contact_note.txt. With no clip to hold it against, Fact is null and only the least share counts. */
void CheckFloor(FAutomationTestBase& Test, FScoreLog (&Logs)[2], const FString& What, const FMurimHeroClipFact* Fact,
                double LeastShare)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		FFloorLog& Log = Logs[Side].Floor;
		Log.End();
		const FString Foot = What + (Side == 0 ? TEXT(", left") : TEXT(", right"));
		const double Data = Fact ? PlantedShare(*Fact, Side) : 0.0;
		const double Least = Fact ? Data - 0.05 : LeastShare;
		const double Most = Fact ? Data + 2.0 * FFloorLog::EdgeSec / Fact->DurationSec + 0.02 : 1.0;
		Test.AddInfo(
		    FString::Printf(TEXT("%s: %s, wanted %.0f to %.0f%%"), *Foot, *Log.ToText(), 100.0 * Least, 100.0 * Most));
		Test.TestTrue(Foot + TEXT(": there were contacts to judge"), Log.Contacts >= 2);
		Test.TestTrue(Foot + TEXT(": no sole is dragged along the floor, whatever anyone calls it"),
		              Log.WorstDragCm <= GMaxDriftCm);
		Test.TestTrue(Foot + TEXT(": it is on the floor as much as the clip data says"),
		              Log.Share() >= Least && Log.Share() <= Most);
		Test.TestTrue(Foot + TEXT(": no sole sinks into the floor"), Log.LowestCm >= -GStepClearCm);
	}
}

void CheckPaceChange(FAutomationTestBase& Test, const FGaitRow& From, const FGaitRow& To, double Dt,
                     const FVector2D& Slabs)
{
	FHeroBench Bench;
	Bench.Floor.PavingCm = Slabs.X;
	Bench.Floor.FallCm = Slabs.Y;
	FScoreLog Logs[2];
	for (int32 Round = 0; Round < 4; ++Round)
	{
		Bench.Go(0.0, From.bSprint, From.bWalk);
		Bench.Run(2.0 + 0.13 * Round - Dt, Dt);
		for (FScoreLog& Log : Logs)
		{
			Log.bWas = false;
			Log.Floor.End();
		}
		// A slide on the first frame of the new gait is measured from the last frame of the old one.
		Bench.Follow(Dt, Dt, Logs);
		Bench.Go(0.0, To.bSprint, To.bWalk);
		Bench.Follow(1.2, Dt, Logs);
	}
	const FString What = FString::Printf(TEXT("%s to %s on %.1f cm paving, %.1f cm fall at %.0f fps"), From.Name,
	                                     To.Name, Slabs.X, Slabs.Y, 1.0 / Dt);
	CheckScore(Test, Logs, What);
	const FMurimHeroClipSet& Clips = Bench.Core.Clips;
	CheckFloor(Test, Logs, What, nullptr,
	           FMath::Min(PlantedShare(Clips.Fact(SteadyClip(From, false, true)), 0),
	                      PlantedShare(Clips.Fact(SteadyClip(To, false, true)), 0)) -
	               0.1);
}
} // namespace

/**
 * T-ENG-48 without the solver's own word for it: the feet over all of the time the clips want them on the ground. The
 * baseline's list: each steady gait on flat ground, a ramp and stairs, 90 and 180 degree turns and every gait change.
 * In a turn the body can leave a foot further behind than a leg is long, so there she may take a step. A step is a
 * sole seen clearly off the floor, at most one for each foot and turn. Everything lower counts as sliding.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimScoreTest, "Murim.Runtime.HeroAnim.ScoreWindow", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimScoreTest::RunTest(const FString&)
{
	struct FGround
	{
		const TCHAR* Name;
		double SlopeRise;
		double TreadCm;
		double RiseCm;
	};
	const FGround Grounds[] = {{TEXT("flat"), 0.0, 0.0, 0.0},
	                           {TEXT("12 degree ramp"), 0.2126, 0.0, 0.0},
	                           {TEXT("public flight"), 0.0, 29.5, 17.9}};
	for (const double Dt : GTimeSteps)
	{
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		const int32 DtShift = Dt > 0.02 ? 0 : 1;
		const FString Rate = FString::Printf(TEXT(" at %.0f fps"), 1.0 / Dt);
		for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(GGaits); ++GaitIdx)
		{
			const FGaitRow& Gait = GGaits[GaitIdx];
			for (int32 GroundIdx = 0; GroundIdx < UE_ARRAY_COUNT(Grounds); ++GroundIdx)
			{
				if (!bCanonicalDt && GaitIdx != (GroundIdx + DtShift) % UE_ARRAY_COUNT(GGaits))
				{
					continue;
				}
				const FGround& Ground = Grounds[GroundIdx];
				for (const bool bUp : {true, false})
				{
					if (!bCanonicalDt && ((Dt > 0.02) ? !bUp : bUp))
					{
						continue;
					}
					if (bCanonicalDt && GroundIdx == 1 && !bUp)
					{
						continue;
					}
					FHeroBench Bench;
					Bench.Floor.SlopeRise = Ground.SlopeRise;
					Bench.Floor.TreadCm = Ground.TreadCm;
					Bench.Floor.RiseCm = Ground.RiseCm;
					Bench.Floor.LengthCm = 5000.0;
					Bench.Root.X = bUp ? 100.0 : 4900.0;
					Bench.Model.Reset(bUp ? 0.0 : 180.0);
					Bench.Go(bUp ? 0.0 : 180.0, Gait.bSprint, Gait.bWalk);
					Bench.Run(Ground.TreadCm > 0.0 ? 1.8 : 1.0, Dt);
					FScoreLog Logs[2];
					Bench.Follow(Gait.bWalk ? 2.6 : 2.0, Dt, Logs);
					const FString What =
					    FString::Printf(TEXT("%s, %s %s"), Gait.Name, Ground.Name, bUp ? TEXT("up") : TEXT("down")) +
					    Rate;
					CheckScore(*this, Logs, What);
					const EMurimHeroClip Clip = SteadyClip(Gait, Ground.TreadCm > 0.0, bUp);
					CheckFloor(*this, Logs, What, &Bench.Core.Clips.Fact(Clip), 0.0);
				}
			}
			for (const double Turn : {90.0, -90.0, 180.0})
			{
				if (bCanonicalDt)
				{
					if ((Gait.bSprint && Turn == 90.0) || (!Gait.bSprint && Turn == -90.0))
					{
						continue;
					}
				}
				else if (Dt > 0.02 ? Turn != 90.0 : Turn != 180.0)
				{
					continue;
				}
				FHeroBench Bench;
				Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
				// The third corner of a continuous jog used to drag the outside foot on the paving.
				const bool bJogLap = bCanonicalDt && !Gait.bWalk && !Gait.bSprint && Turn == 90.0;
				Bench.Run(bJogLap ? 2.0 : 1.0, Dt);
				FScoreLog Logs[2];
				const int32 Turns = bJogLap ? 5 : 2;
				for (int32 Leg = 1; Leg <= Turns; ++Leg)
				{
					Bench.Go(Turn * Leg, Gait.bSprint, Gait.bWalk);
					Bench.Follow(1.37, Dt, Logs);
				}
				const FString What = FString::Printf(TEXT("%s turning %.0f"), Gait.Name, Turn) + Rate;
				CheckScore(*this, Logs, What, Turns);
				const FMurimHeroClipFact& Fact = Bench.Core.Clips.Fact(SteadyClip(Gait, false, true));
				CheckFloor(*this, Logs, What, nullptr, PlantedShare(Fact, 0) - 0.1);
			}
			for (int32 NextIdx = 0; NextIdx < UE_ARRAY_COUNT(GGaits); ++NextIdx)
			{
				if (NextIdx == GaitIdx)
				{
					continue;
				}
				if (!bCanonicalDt && NextIdx != (GaitIdx + 1) % UE_ARRAY_COUNT(GGaits))
				{
					continue;
				}
				const FGaitRow& Next = GGaits[NextIdx];
				CheckPaceChange(*this, Gait, Next, Dt, FVector2D::ZeroVector);
				CheckPaceChange(*this, Gait, Next, Dt, FVector2D(0.5, 0.0));
				CheckPaceChange(*this, Gait, Next, Dt, FVector2D(0.0, 0.7));
			}
		}
	}

	// The check itself has to fail for a foot that is let go and slides, which the old one could not see.
	FScoreLog Sliding;
	FMurimHeroFootReport Foot;
	Foot.bScorePlanted = true;
	Foot.bHeld = true;
	Foot.FloorZCm = 0.0;
	Sliding.Add(Foot, 0.0);
	Foot.bHeld = false;
	Foot.bOutOfReach = true;
	Foot.SoleCm.X = 5.0;
	Sliding.Add(Foot, 0.1);
	TestTrue(TEXT("Five centimetres after the hold is lost count as drift"), Sliding.WorstDriftCm > GMaxDriftCm);
	TestTrue(TEXT("and as a slide"), Sliding.WorstSlideCm > GMaxDriftCm);
	FScoreLog Skimming = Sliding;
	Skimming.WorstSlideCm = 0.0;
	Foot.SoleCm = FVector(12.0, 0.0, 0.9 * GStepClearCm);
	Skimming.Add(Foot, 0.2);
	TestTrue(TEXT("A foot pulled along just over the floor still slides"),
	         Skimming.WorstSlideCm > GMaxDriftCm && Skimming.Steps == 0);
	FScoreLog Stepping;
	Foot.SoleCm = FVector::ZeroVector;
	Stepping.Add(Foot, 0.0);
	Foot.SoleCm = FVector(20.0, 0.0, 6.0);
	Stepping.Add(Foot, 0.1);
	Foot.SoleCm = FVector(40.0, 0.0, 0.0);
	Stepping.Add(Foot, 0.2);
	TestTrue(TEXT("A foot that is lifted over counts as one step and no slide"),
	         Stepping.Steps == 1 && Stepping.WorstSlideCm <= 0.0 && Stepping.WorstDriftCm > GMaxDriftCm);

	// And the one without a window has to fail for a foot that every flag calls lifted.
	FFloorLog Dragged;
	FFloorLog Stood;
	FMurimHeroFootReport Airborne;
	Airborne.FloorZCm = 0.0;
	for (int32 Frame = 0; Frame < 16; ++Frame)
	{
		Airborne.SoleCm = FVector(Frame * 5.0 / 11.0, 0.0, 1.5);
		Dragged.Add(Airborne, Frame / 60.0);
		Airborne.SoleCm = FVector::ZeroVector;
		Stood.Add(Airborne, Frame / 60.0);
	}
	Dragged.End();
	Stood.End();
	TestTrue(TEXT("Five centimetres along the floor are a drag even with every flag off"),
	         Dragged.WorstDragCm > GMaxDriftCm && Dragged.Contacts == 1);
	TestTrue(TEXT("A foot that stands is a contact and no drag"), Stood.WorstDragCm <= 0.0 && Stood.Contacts == 1);
	return true;
}

namespace
{
/** How far the drawn sandal is inside the steps: the shortest way out, forward, back or up. */
struct FStoneLog
{
	double ToesCm = 0.0; // Ball or toe tip
	double HeelCm = 0.0;
	double BelowCm = 0.0; // The ball straight down from the floor over it, as the depth rule of contact_note.txt has it
	int32 HeelFrames = 0;
	int32 Frames = 0;
	FString Where = TEXT("nowhere");
	FString BelowWhere = TEXT("nowhere");

	static double WayOut(const FCodeFloor& Floor, const FVector& At)
	{
		const double Up = Floor.HeightAt(At.X) - At.Z;
		for (double Aside = 0.1; Aside < Up; Aside += 0.1)
		{
			if (FMath::Min(Floor.HeightAt(At.X - Aside), Floor.HeightAt(At.X + Aside)) <= At.Z)
			{
				return Aside;
			}
		}
		return FMath::Max(0.0, Up);
	}

	void Add(const FHeroBench& Bench, int32 Side, const FString& What)
	{
		const FMurimHeroLeg& Leg = Bench.Rig.Legs[Side];
		const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
		const FTransform& World = Bench.Core.GetInput().ComponentToWorld;
		const FTransform Foot = Pose[Leg.Foot] * World;
		const FVector Ball = Bench.Core.ReportFoot(Side).SoleCm;
		const FVector Heel = Foot.TransformPosition(Leg.FlatFromFoot.UnrotateVector(Leg.HeelFromAnkle));
		const FVector Ahead = ((Pose[Leg.Ball] * World).GetRotation() * Leg.FlatFromBall.Inverse()).GetForwardVector();
		const double Toes =
		    FMath::Max(WayOut(Bench.Floor, Ball), WayOut(Bench.Floor, Ball + Ahead * FMurimHeroRig::ToeAheadCm));
		const double Back = WayOut(Bench.Floor, Heel);
		Where = Toes > ToesCm ? What : Where;
		ToesCm = FMath::Max(ToesCm, Toes);
		HeelCm = FMath::Max(HeelCm, Back);
		HeelFrames += Back > GInStoneCm ? 1 : 0;
		const double Below = Bench.Floor.HeightAt(Ball.X) - Ball.Z;
		BelowWhere = Below > BelowCm ? What : BelowWhere;
		BelowCm = FMath::Max(BelowCm, Below);
		++Frames;
	}
};
} // namespace

/**
 * T-ENG-48: no sandal goes through a step, up or down, wherever the flight begins in her stride. One start distance
 * proves nothing: the fault this was written for showed in one frame of one run in eight.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimStepsTest, "Murim.Runtime.HeroAnim.OverSteps", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimStepsTest::RunTest(const FString&)
{
	// Preserve 8 distinct stride-phase start distances (the original fault appeared in 1 of 8 runs) across 30/60/120
	// Hz.
	constexpr int32 Starts = 8;
	for (const FGaitRow& Gait : GGaits)
	{
		for (const bool bUp : {true, false})
		{
			FStoneLog Log;
			for (int32 Run = 0; Run < Starts; ++Run)
			{
				// Use 30/60 Hz on most phase starts and 120 Hz on Run==5 so all 3 timesteps + all 8 phases are checked.
				const double Dt = (Run == 5) ? GTimeSteps[2] : GTimeSteps[Run % 2];
				const double FromCm = 150.0 + 18.0 * Run + 6.7 * (Run % 3);
				FHeroBench Bench;
				Bench.Floor.TreadCm = 29.5;
				Bench.Floor.RiseCm = 17.9;
				Bench.Floor.LengthCm = 29.5 * 40.0;
				Bench.Root.X = bUp ? -FromCm : Bench.Floor.LengthCm + FromCm;
				Bench.Model.Reset(bUp ? 0.0 : 180.0);
				Bench.Run(0.3, Dt);
				Bench.Go(bUp ? 0.0 : 180.0, Gait.bSprint, Gait.bWalk);
				const int32 Frames = FMath::RoundToInt32((Gait.bWalk ? 2.2 : 1.4) / Dt);
				for (int32 Frame = 0; Frame < Frames; ++Frame)
				{
					Bench.Step(Dt);
					const FString What =
					    FString::Printf(TEXT("%.0f cm before it, %.0f fps, %.2f s"), FromCm, 1.0 / Dt, Frame * Dt);
					Log.Add(Bench, 0, What);
					Log.Add(Bench, 1, What);
				}
			}
			const FString What = FString::Printf(TEXT("%s %s a flight"), Gait.Name, bUp ? TEXT("up") : TEXT("down"));
			AddInfo(FString::Printf(TEXT("%s, %d starts: toes %.1f cm in the stone at most (%s), heel %.1f cm and over "
			                             "%.0f cm in %d of %d, ball %.1f cm below its floor (%s)"),
			                        *What, Starts, Log.ToesCm, *Log.Where, Log.HeelCm, GInStoneCm, Log.HeelFrames,
			                        Log.Frames, Log.BelowCm, *Log.BelowWhere));
			TestTrue(What + TEXT(": ball and toes stay out of the steps"), Log.ToesCm <= GInStoneCm);
			TestTrue(What + TEXT(": the ball never sinks below its floor"), Log.BelowCm <= GStepClearCm);
			TestTrue(What + TEXT(": a heel hardly ever brushes a riser"), Log.HeelFrames <= 0.005 * Log.Frames);
		}
	}
	return true;
}

namespace
{
/** How far the drawn foot leaves the pitch of its clip as it lands, read from the clip and the pose alone. */
struct FStrikeLog
{
	double WorstOffDeg = 0.0;
	double WorstExtraDegPerSec = 0.0; // Turned faster than the clip turns it
	int32 Strikes = 0;
	FString Where = TEXT("nowhere");

	void Add(const FHeroBench& Bench, int32 Side, double Dt, double Sec)
	{
		const FMurimHeroScore& Score = Bench.Core.GetInput().Score;
		const FMurimHeroFootPlan& Plan = Score.Feet[Side];
		const bool bSoon = !Plan.bPlant && Plan.SecToStrike < 0.1;
		const bool bStrikes = Plan.bPlant && bWasSoon;
		if ((!bSoon && !bStrikes) || Score.SampleCount != 1)
		{
			bWasSoon = false;
			return;
		}
		TArray<FTransform> Local;
		TArray<FTransform> Clip;
		Bench.Kit.Sample(Score.Samples[0].Clip, Score.Samples[0].Time01, Local);
		Bench.Rig.ToComponent(Local, Clip);
		const FMurimHeroLeg& Leg = Bench.Rig.Legs[Side];
		const double ClipDeg = Leg.PrintOf(Clip[Leg.Foot], FVector::UpVector).PitchDeg;
		const double DrawnDeg = Bench.Core.GetResult().Prints[Side].PitchDeg; // Against the slope she walks on
		if (FMath::Abs(DrawnDeg - ClipDeg) > WorstOffDeg)
		{
			WorstOffDeg = FMath::Abs(DrawnDeg - ClipDeg);
			Where = FString::Printf(TEXT("%.2f s, %.3f s before the strike, %+.1f instead of %+.1f"), Sec,
			                        bSoon ? Plan.SecToStrike : 0.0, DrawnDeg, ClipDeg);
		}
		if (bWasSoon)
		{
			const double Extra = FMath::Abs(DrawnDeg - LastDrawnDeg) - FMath::Abs(ClipDeg - LastClipDeg);
			WorstExtraDegPerSec = FMath::Max(WorstExtraDegPerSec, Extra / Dt);
		}
		LastDrawnDeg = DrawnDeg;
		LastClipDeg = ClipDeg;
		Strikes += bStrikes ? 1 : 0;
		bWasSoon = bSoon;
	}

private:
	double LastDrawnDeg = 0.0;
	double LastClipDeg = 0.0;
	bool bWasSoon = false;
};
} // namespace

namespace
{
constexpr double GFootWayCm = 10.0; // In one frame of any length, and on top of it a little more than on level ground

/** How far a foot in the air goes in one frame, against what it may at her pace. It travels, and is never placed. */
struct FFootWay
{
	double Off = 0.0; // Above one it was put somewhere else
	int32 Over = 0;
	FString Where = TEXT("nowhere");

	static double Allowed(double SpeedCmPerSec, double Dt)
	{
		return GFootWayCm + (SpeedCmPerSec > 480.0 ? 1700.0 : SpeedCmPerSec > 200.0 ? 1000.0 : 700.0) * Dt;
	}
	void Begin()
	{
		bKnown[0] = bKnown[1] = false;
	}
	void Add(int32 Side, const FMurimHeroFootReport& Foot, double SpeedCmPerSec, double Dt, const FString& What)
	{
		// Slowing down, a foot may still finish the stride it was in.
		FastCmPerSec[Side] =
		    bKnown[Side] ? FMath::Max(SpeedCmPerSec, FastCmPerSec[Side] - GSlowsCmPerSec2 * Dt) : SpeedCmPerSec;
		const double Went = FVector::Dist(Foot.SoleCm, Before[Side]);
		const double Now = Went / Allowed(FastCmPerSec[Side], Dt);
		if (bKnown[Side] && !(Foot.bHeld && bHeld[Side]))
		{
			Over += Now > 1.0 ? 1 : 0;
			Where = Now > Off ? FString::Printf(TEXT("%.1f cm, %s"), Went, *What) : Where;
			Off = FMath::Max(Off, Now);
		}
		Before[Side] = Foot.SoleCm;
		bHeld[Side] = Foot.bHeld;
		bKnown[Side] = true;
	}

private:
	static constexpr double GSlowsCmPerSec2 = 600.0;
	FVector Before[2];
	double FastCmPerSec[2] = {0.0, 0.0};
	bool bHeld[2] = {false, false};
	bool bKnown[2] = {false, false};
};
} // namespace

namespace
{
/** What a foot does on the way over the real flight, judged by the stone itself and not by the solver's reading. */
struct FFlightLog
{
	double HangSec = 0.0; // The longest a sole stays off the ground without a break while she is at rest
	FString HangWhere = TEXT("nowhere");
	double SunkCm = 0.0; // A held sole below its slab
	FString SunkWhere = TEXT("nowhere");
	double OverCm = 0.0; // Or over the highest stone from heel to toe
	FString OverWhere = TEXT("nowhere");
	int32 Contacts = 0;
	int32 Sunk = 0;
	int32 NeverLands = 0;
	FString NeverWhere = TEXT("nowhere");
	double DragCm = 0.0;
	FString DragWhere = TEXT("nowhere");

	void Add(const FHeroBench& Bench, const FMurimHeroFootReport& Foot, double Dt, const FString& What)
	{
		const double Height = Foot.SoleCm.Z - Bench.Floor.SlabAt(Foot.SoleCm.X);
		const bool bRests = Bench.Model.GetMotion().Phase == EMurimHeroPhase::Idle;
		OffSec = bRests && Foot.SoleCm.Z - Under(Bench, Foot.SoleCm.X) > 1.5 ? OffSec + Dt : 0.0;
		HangWhere = OffSec > HangSec ? What : HangWhere;
		HangSec = FMath::Max(HangSec, OffSec);
		if (Foot.bHeld)
		{
			Contacts += bWasHeld ? 0 : 1;
			bWasSunk &= bWasHeld;
			Sunk += Height < -GInStoneCm && !bWasSunk ? 1 : 0;
			bWasSunk |= Height < -GInStoneCm;
			SunkWhere = -Height > SunkCm ? What : SunkWhere;
			SunkCm = FMath::Max(SunkCm, -Height);
			const double Over = Foot.SoleCm.Z - Under(Bench, Foot.SoleCm.X); // Held is only what the solver says
			OverWhere = Over > OverCm ? What : OverWhere;
			OverCm = FMath::Max(OverCm, Over);
		}
		bWasHeld = Foot.bHeld;
		// The clips want it down for a while and it never comes down.
		if (Foot.bScorePlanted)
		{
			WantedSec += Dt;
			bCame |= Foot.bHeld;
		}
		else
		{
			if (WantedSec > 0.1 && !bCame)
			{
				++NeverLands;
				NeverWhere = What;
			}
			WantedSec = 0.0;
			bCame = false;
		}
	}

private:
	/** The highest stone from heel to toe. That is what a sole rests on when it bridges a joint. */
	static double Under(const FHeroBench& Bench, double X)
	{
		const double Way =
		    FMath::Cos(FMath::DegreesToRadians(Bench.Model.GetMotion().FacingYawDeg)) >= 0.0 ? 1.0 : -1.0;
		double Top = -UE_BIG_NUMBER;
		for (double Along = -FMurimHeroRig::HeelToBallCm; Along <= FMurimHeroRig::ToeAheadCm; Along += 1.0)
		{
			Top = FMath::Max(Top, Bench.Floor.HeightAt(X + Way * Along));
		}
		return Top;
	}

	double OffSec = 0.0;
	bool bWasHeld = false;
	bool bWasSunk = false;
	bool bCame = false;
	double WantedSec = 0.0;
};

/** Over the flight from one start distance, and a stop somewhere: on the flight, just past it or further on. */
void RunFlight(const FGaitRow& Gait, bool bUp, int32 Run, FFlightLog (&Logs)[2], FStoneLog& Stone)
{
	const double Dt = GTimeSteps[Run % 3];
	const double FromCm = 40.0 + 11.3 * Run;
	const double StopCm = Run % 4 == 3 ? 420.0 + 7.0 * Run : 620.0 + 9.0 * Run;
	FHeroBench Bench;
	Bench.Floor.bCity = true;
	Bench.Floor.TreadCm = 28.9;
	Bench.Floor.RiseCm = 16.5;
	Bench.Floor.JointAtCm = Run % 2 == 0 ? -10.0 : 10.0;
	Bench.Root.X = bUp ? -9.0 - FromCm : 580.0 + FromCm;
	Bench.Model.Reset(bUp ? 0.0 : 180.0);
	Bench.Run(0.3, Dt);
	Bench.Go(bUp ? 0.0 : 180.0, Gait.bSprint, Gait.bWalk);
	FFloorLog Floors[2];
	double RestSec = 0.0;
	for (int32 Frame = 0; Frame * Dt < 20.0 && RestSec < 1.0; ++Frame)
	{
		if ((bUp ? Bench.Root.X : 571.0 - Bench.Root.X) > StopCm)
		{
			Bench.Halt();
		}
		Bench.Step(Dt);
		RestSec = Bench.Model.GetMotion().Phase == EMurimHeroPhase::Idle ? RestSec + Dt : 0.0;
		const FString What = FString::Printf(TEXT("run %d, %.0f fps, %.2f s"), Run, 1.0 / Dt, Frame * Dt);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FMurimHeroFootReport Report = Bench.Core.ReportFoot(Side);
			FMurimHeroAnimCore::FindFloor(Bench.Floor, Report);
			Logs[Side].Add(Bench, Report, Dt, What);
			Stone.Add(Bench, Side, What);
			Floors[Side].Add(Report, Frame * Dt);
		}
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Floors[Side].End();
		Logs[Side].DragCm = Floors[Side].WorstDragCm;
		Logs[Side].DragWhere = FString::Printf(TEXT("run %d, %.0f fps, %s"), Run, 1.0 / Dt, *Floors[Side].Where);
	}
}
} // namespace

namespace
{
/** What happens on the flight after she has set off. */
enum class EOnFlight : uint8
{
	GoesOn,
	Stops,
	ChangesPace
};

/** Sets off this near a flight, and then stops on it or changes her pace there. */
struct FNearFlight
{
	int32 Gait = 0;
	bool bUp = true;
	double FromCm = 100.0;
	EOnFlight Then = EOnFlight::GoesOn;
	double AfterCm = 0.0; // Since she set off
	double Dt = 1.0 / 60.0;
};

void RunNearFlight(const FNearFlight& Run, FFootWay& Way, double& InOutTurnDegPerSec)
{
	const double Yaw = Run.bUp ? 0.0 : 180.0;
	FHeroBench Bench;
	Bench.Floor.bCity = true;
	Bench.Floor.TreadCm = 28.9;
	Bench.Floor.RiseCm = 16.5;
	Bench.Root.X = Run.bUp ? -9.0 - Run.FromCm : 571.0 + Run.FromCm;
	const double From = Bench.Root.X;
	Bench.Model.Reset(Yaw);
	Bench.Run(0.4, Run.Dt);
	Bench.Go(Yaw, GGaits[Run.Gait].bSprint, GGaits[Run.Gait].bWalk);
	const TCHAR* const Names[] = {TEXT("goes on"), TEXT("stops"), TEXT("changes pace")};
	const FString What = FString::Printf(TEXT("%s %s from %.0f cm, %s after %.0f, %.0f fps"), GGaits[Run.Gait].Name,
	                                     Run.bUp ? TEXT("up") : TEXT("down"), Run.FromCm,
	                                     Names[static_cast<int32>(Run.Then)], Run.AfterCm, 1.0 / Run.Dt);
	const double Seconds = Run.Then == EOnFlight::GoesOn ? 1.6 : Run.AfterCm / (Run.Gait == 0 ? 60.0 : 180.0) + 1.6;
	for (int32 Frame = 0; Frame * Run.Dt < Seconds; ++Frame)
	{
		if (Run.Then != EOnFlight::GoesOn && FMath::Abs(Bench.Root.X - From) > Run.AfterCm)
		{
			const FGaitRow& Next = GGaits[(Run.Gait + 1) % 3];
			Run.Then == EOnFlight::Stops ? Bench.Halt() : Bench.Go(Yaw, Next.bSprint, Next.bWalk);
		}
		Bench.Step(Run.Dt);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroFootReport Foot = Bench.Core.ReportFoot(Side);
			Way.Add(Side, Foot, Bench.Model.GetMotion().SpeedCmPerSec, Run.Dt,
			        FString::Printf(TEXT("%s, %.2f s"), *What, Frame * Run.Dt));
		}
	}
	InOutTurnDegPerSec = FMath::Max(InOutTurnDegPerSec, Bench.WorstTurnDegPerSec);
}

} // namespace

/**
 * T-ENG-48: the public flight in the city has treads of uneven depth, worn noses, joints and a trench before its first
 * step. No foot hangs once she stands, none stands in the stone, and every one the clips put down comes down.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimCityFlightTest, "Murim.Runtime.HeroAnim.CityFlight",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimCityFlightTest::RunTest(const FString&)
{
	for (const FGaitRow& Gait : GGaits)
	{
		for (const bool bUp : {true, false})
		{
			FStoneLog Stone;
			FFlightLog Worst;
			// Include Run==3 (Run % 4 == 3 on-flight stop) for every (Gait, bUp) with enough full-length runs for >= 8
			// contacts/run.
			TArray<int32> RunIds = Gait.bWalk ? TArray<int32>{0, 1, 3, 4} : TArray<int32>{0, 1, 2, 3, 4, 5};
			if (Gait.bSprint && bUp)
			{
				RunIds.Add(18); // At 30 Hz this approach used to put the toes 3.3 cm into a tread.
			}
			for (const int32 Run : RunIds)
			{
				FFlightLog Logs[2];
				RunFlight(Gait, bUp, Run, Logs, Stone);
				for (const FFlightLog& Log : Logs)
				{
					Worst.HangWhere = Log.HangSec > Worst.HangSec ? Log.HangWhere : Worst.HangWhere;
					Worst.HangSec = FMath::Max(Worst.HangSec, Log.HangSec);
					Worst.SunkWhere = Log.SunkCm > Worst.SunkCm ? Log.SunkWhere : Worst.SunkWhere;
					Worst.SunkCm = FMath::Max(Worst.SunkCm, Log.SunkCm);
					Worst.OverWhere = Log.OverCm > Worst.OverCm ? Log.OverWhere : Worst.OverWhere;
					Worst.OverCm = FMath::Max(Worst.OverCm, Log.OverCm);
					Worst.NeverWhere = Log.NeverLands > 0 ? Log.NeverWhere : Worst.NeverWhere;
					Worst.DragWhere = Log.DragCm > Worst.DragCm ? Log.DragWhere : Worst.DragWhere;
					Worst.DragCm = FMath::Max(Worst.DragCm, Log.DragCm);
					Worst.Contacts += Log.Contacts;
					Worst.Sunk += Log.Sunk;
					Worst.NeverLands += Log.NeverLands;
				}
			}
			const FString What = FString::Printf(TEXT("%s %s"), Gait.Name, bUp ? TEXT("up") : TEXT("down"));
			AddInfo(FString::Printf(
			    TEXT("%s: %.2f s in the air at rest (%s), %d of %d contacts in the stone, worst %.1f cm (%s), %d "
			         "never land (%s), toes %.1f cm in the stone (%s), drag %.1f cm (%s)"),
			    *What, Worst.HangSec, *Worst.HangWhere, Worst.Sunk, Worst.Contacts, Worst.SunkCm, *Worst.SunkWhere,
			    Worst.NeverLands, *Worst.NeverWhere, Stone.ToesCm, *Stone.Where, Worst.DragCm, *Worst.DragWhere));
			TestTrue(What + TEXT(": at rest no foot is off the ground for more than 0.3 s"),
			         Worst.HangSec <= GLongestHangSec);
			TestEqual(What + TEXT(": no foot stands in the stone"), Worst.Sunk, 0);
			AddInfo(FString::Printf(TEXT("%s: a held sole is at most %.1f cm over the stone (%s)"), *What, Worst.OverCm,
			                        *Worst.OverWhere));
			TestTrue(What + TEXT(": a foot that is held is on the stone"), Worst.OverCm <= 3.0);
			TestEqual(What + TEXT(": every foot the clips put down comes down"), Worst.NeverLands, 0);
			TestTrue(What + TEXT(": ball and toes stay out of the steps"), Stone.ToesCm <= GInStoneCm);
			TestTrue(What + TEXT(": no sole drags"), Worst.DragCm <= GMaxDriftCm);
			TestTrue(What + TEXT(": there are contacts to judge"), Worst.Contacts >= 8 * RunIds.Num());
		}
	}
	return true;
}

/**
 * T-ENG-48: a foot in the air travels to where it lands and is never placed there, also when the stairs begin in the
 * middle of her first steps, when she stops on the flight and when she changes her pace on it.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimTravelTest, "Murim.Runtime.HeroAnim.FeetTravel", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimTravelTest::RunTest(const FString&)
{
	for (const EOnFlight Then : {EOnFlight::GoesOn, EOnFlight::Stops, EOnFlight::ChangesPace})
	{
		const TCHAR* const Names[] = {TEXT("a start right at the flight"), TEXT("a stop on the flight"),
		                              TEXT("a change of pace on the flight")};
		for (int32 Gait = 0; Gait < 3; ++Gait)
		{
			FFootWay Way;
			double TurnDegPerSec = 0.0;
			for (int32 Run = 0; Run < 2; ++Run)
			{
				const double From = Then == EOnFlight::GoesOn ? 30.0 + 55.0 * Run : 30.0 + 60.0 * Run;
				const double After = From + 40.0 + 110.0 * Run;
				const double RunDt = (Run == 1 && Then != EOnFlight::ChangesPace) ? 1.0 / 120.0 : 1.0 / 60.0;
				Way.Begin();
				RunNearFlight(FNearFlight{Gait, Run % 2 == 0, From, Then, After, RunDt}, Way, TurnDegPerSec);
			}
			const FString What = FString::Printf(TEXT("%s, %s"), GGaits[Gait].Name, Names[static_cast<int32>(Then)]);
			AddInfo(FString::Printf(TEXT("%s: a foot in the air goes %.2f of what it may in a frame (%s), %d frames "
			                             "over it, joints %.0f deg/s"),
			                        *What, Way.Off, *Way.Where, Way.Over, TurnDegPerSec));
			TestTrue(What + TEXT(": a foot in the air travels and is never placed"), Way.Off <= 1.0);
			TestTrue(What + TEXT(": no joint is flung"), TurnDegPerSec < GMaxJointDegPerSec);
		}
	}
	return true;
}

/**
 * T-ENG-48: a foot comes down the way its clip brings it down, heel first with the toes up. Only a real step under the
 * heel may turn it: on level ground and on a slope nothing does, at any gait.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHeelFirstTest, "Murim.Runtime.HeroAnim.HeelFirst",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHeelFirstTest::RunTest(const FString&)
{
	const FCodeKit HeelFirst(90.0, 19.0);
	const TPair<const TCHAR*, double> Slopes[] = {
	    {TEXT("on level ground"), 0.0}, {TEXT("up 12 degrees"), 0.2126}, {TEXT("down 12 degrees"), -0.2126}};
	const IHeroKit* const Usual = GHeroKit;
	for (const IHeroKit* const Kit : {static_cast<const IHeroKit*>(&HeelFirst), Usual})
	{
		TGuardValue<const IHeroKit*> Guard(GHeroKit, Kit);
		for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(GGaits); ++GaitIdx)
		{
			const FGaitRow& Gait = GGaits[GaitIdx];
			for (int32 SlopeIdx = 0; SlopeIdx < UE_ARRAY_COUNT(Slopes); ++SlopeIdx)
			{
				if (Kit == Usual && SlopeIdx != GaitIdx)
				{
					continue;
				}
				const TPair<const TCHAR*, double>& Slope = Slopes[SlopeIdx];
				// Orthogonal Dt across (Gait, Slope) covering all 3 timesteps while collecting >= 9 strikes per case.
				const double Dt = Gait.bWalk     ? GTimeSteps[0]
				                  : Gait.bSprint ? GTimeSteps[(Kit == &HeelFirst && SlopeIdx == 2) ? 2 : (SlopeIdx % 2)]
				                                 : GTimeSteps[SlopeIdx == 1 ? 0 : 1];
				const double WatchSec = Gait.bWalk ? 11.5 : (Gait.bSprint ? 5.0 : 7.0);
				FStrikeLog Log;
				FHeroBench Bench;
				Bench.Floor.SlopeRise = Slope.Value;
				Bench.Root.X = 50.0;
				Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
				Bench.Run(1.0, Dt);
				FStrikeLog Sides[2] = {Log, Log};
				for (int32 Frame = 0; Frame * Dt < WatchSec; ++Frame)
				{
					Bench.Step(Dt);
					Sides[0].Add(Bench, 0, Dt, Frame * Dt);
					Sides[1].Add(Bench, 1, Dt, Frame * Dt);
				}
				Log = Sides[Sides[1].WorstOffDeg > Sides[0].WorstOffDeg ? 1 : 0];
				Log.WorstExtraDegPerSec = FMath::Max(Sides[0].WorstExtraDegPerSec, Sides[1].WorstExtraDegPerSec);
				Log.Strikes = FMath::Min(Sides[0].Strikes, Sides[1].Strikes);
				const FString What = FString::Printf(TEXT("%s %s, %s"), Gait.Name, Slope.Key,
				                                     Kit == &HeelFirst ? TEXT("heel first") : TEXT("the usual clips"));
				AddInfo(FString::Printf(TEXT("%s: %.1f degrees off the clip at most (%s), turned %.0f deg/s faster "
				                             "than the clip, %d strikes"),
				                        *What, Log.WorstOffDeg, *Log.Where, Log.WorstExtraDegPerSec, Log.Strikes));
				TestTrue(What + TEXT(": there are strikes to judge"), Log.Strikes >= 9);
				TestTrue(What + TEXT(": the foot lands as the clip has it"), Log.WorstOffDeg <= 2.0);
				TestTrue(What + TEXT(": nothing slaps it down"), Log.WorstExtraDegPerSec <= 60.0);
			}
		}
	}
	return true;
}

namespace
{
constexpr double GMostHipDropCm = 27.0; // What the poser may do, and a little for its spring

/** How she stands at a ledge from one second after a stop on. */
struct FLedgeLog
{
	int32 Stops = 0;
	int32 Steps = 0; // Frames in which a sole moves
	double GapCm = 0.0;
	double HipCm = 0.0;
	double StretchCm = 0.0;
	double KneeCm = 0.0;
	double CrossedCm = 0.0; // The right foot to the left of the left one
	FString StepWhere = TEXT("nowhere");
	FString GapWhere = TEXT("nowhere");

	/** Down to the highest ground under the whole sole, from heel to toe and from side to side. */
	static double GapOf(const FHeroBench& Bench, int32 Side)
	{
		const FMurimHeroPrint& Print = Bench.Core.GetResult().Prints[Side];
		const FVector Along = MurimHeroMath::YawQuat(Print.YawDeg).GetForwardVector();
		double Top = -UE_BIG_NUMBER;
		for (double At = -FMurimHeroRig::HeelToBallCm; At <= FMurimHeroRig::ToeAheadCm; At += 1.0)
		{
			for (const double Beside : {-3.5, 0.0, 3.5})
			{
				Top = FMath::Max(Top, Bench.Floor.HeightAt(Print.BallCm.X + Along.X * At - Along.Y * Beside));
			}
		}
		return Print.BallCm.Z - Top;
	}

	void Watch(FHeroBench& Bench, double Dt, const FString& What)
	{
		++Stops;
		const double Tall = Bench.Rig.RefComponent[Bench.Rig.Pelvis].GetLocation().Z;
		FVector Last[2] = {Bench.Core.ReportFoot(0).SoleCm, Bench.Core.ReportFoot(1).SoleCm};
		Bench.ClearLog();
		for (int32 Frame = 0; Frame * Dt < 0.6; ++Frame)
		{
			Bench.Step(Dt);
			for (int32 Side = 0; Side < 2; ++Side)
			{
				const FVector Sole = Bench.Core.ReportFoot(Side).SoleCm;
				const bool bMoved = FVector::Dist(Sole, Last[Side]) > 0.5;
				Last[Side] = Sole;
				Steps += bMoved || !Bench.Core.ReportFoot(Side).bHeld ? 1 : 0; // Moves, or still waits for its step
				StepWhere = bMoved ? What : StepWhere;
				const double Gap = GapOf(Bench, Side);
				GapWhere = Gap > GapCm ? What : GapWhere;
				GapCm = FMath::Max(GapCm, Gap);
			}
			const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
			HipCm = FMath::Max(HipCm, Tall - Pose[Bench.Rig.Pelvis].GetLocation().Z);
		}
		const FMurimHeroPrint(&Prints)[2] = Bench.Core.GetResult().Prints;
		const FVector Right = MurimHeroMath::YawQuat(Bench.Model.GetMotion().FacingYawDeg).GetRightVector();
		CrossedCm = FMath::Max(CrossedCm, FVector::DotProduct(Prints[0].BallCm - Prints[1].BallCm, Right));
		StretchCm = FMath::Max(StretchCm, Bench.WorstStretchCm);
		KneeCm = FMath::Max(KneeCm, Bench.WorstKneeBackCm);
	}
};

/** Measures the level-ground walk braking distance for one exact timestep (no cross-Dt static cache). */
double MeasureWalkBrakeCm(double Dt)
{
	FHeroBench Level;
	Level.Go(0.0, false, true);
	Level.Run(1.5, Dt);
	const double At = Level.Root.X;
	Level.Halt();
	Level.Run(1.0, Dt);
	return Level.Root.X - At;
}

/** Walks to the ledge or along it and stops there, with her middle this far past the edge. */
void StopAtLedge(double LedgeCm, double YawDeg, double PastCm, double Dt, double Brake, FLedgeLog& Log)
{
	FHeroBench Bench;
	Bench.Floor.LedgeCm = LedgeCm;
	const FVector Way = MurimHeroMath::YawQuat(YawDeg).GetForwardVector();
	Bench.Model.Reset(YawDeg);
	constexpr double ApproachCm = 120.0;
	Bench.Root = FVector(PastCm, 0.0, 0.0) - Way * ApproachCm;
	const FVector From = Bench.Root;
	Bench.Run(0.2, Dt);
	Bench.Go(YawDeg, false, true);
	for (int32 Frame = 0; Frame * Dt < 4.0 && FVector::Dist2D(Bench.Root, From) < ApproachCm - Brake; ++Frame)
	{
		Bench.Step(Dt);
	}
	Bench.Halt();
	Bench.Run(1.1, Dt); // 0.4 s to stand still and settle
	const FString What = FString::Printf(TEXT("%.0f cm deep, turned %.0f, %.1f cm past the edge, %.0f fps"), LedgeCm,
	                                     YawDeg, Bench.Root.X, 1.0 / Dt);
	Log.Watch(Bench, Dt, What);
}
} // namespace

/**
 * T-ENG-48: a kerb, a quay step or a ditch where she stops. Her feet find a place there and keep it. A person at a
 * ledge stands on the ledge, or down on the lower ground where it is not far, and never in the air between the two.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimLedgeTest, "Murim.Runtime.HeroAnim.AtALedge", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimLedgeTest::RunTest(const FString&)
{
	const TPair<const TCHAR*, double> Ways[] = {{TEXT("facing it"), 0.0},
	                                            {TEXT("at a slant"), 45.0},
	                                            {TEXT("along it"), 90.0},
	                                            {TEXT("along it the other way"), -90.0},
	                                            {TEXT("with her back to it"), 180.0}};
	double BrakeByDt[UE_ARRAY_COUNT(GTimeSteps)] = {};
	for (int32 Idx = 0; Idx < UE_ARRAY_COUNT(GTimeSteps); ++Idx)
	{
		BrakeByDt[Idx] = MeasureWalkBrakeCm(GTimeSteps[Idx]);
	}
	const double Ledges[] = {18.0, 25.0, 35.0, 45.0, 55.0, 90.0};
	int32 GlobalCount = 0;
	for (int32 LedgeIdx = 0; LedgeIdx < UE_ARRAY_COUNT(Ledges); ++LedgeIdx)
	{
		const double Ledge = Ledges[LedgeIdx];
		const bool bBoundaryLedge = LedgeIdx == 0 || LedgeIdx == 3 || LedgeIdx == 5;
		for (int32 WayIdx = 0; WayIdx < UE_ARRAY_COUNT(Ways); ++WayIdx)
		{
			if (!bBoundaryLedge && (WayIdx != 0 && WayIdx != 2))
			{
				continue;
			}
			const TPair<const TCHAR*, double>& Way = Ways[WayIdx];
			FLedgeLog Log;
			const TArray<double> Pasts = (bBoundaryLedge && (WayIdx == 0 || WayIdx == 2))
			                                 ? TArray<double>{-10.0, 16.0}
			                                 : TArray<double>{(LedgeIdx + WayIdx) % 2 == 0 ? -6.0 : 14.0};
			for (const double Past : Pasts)
			{
				const int32 DtIdx = GlobalCount++ % UE_ARRAY_COUNT(GTimeSteps);
				StopAtLedge(Ledge, Way.Value, Past, GTimeSteps[DtIdx], BrakeByDt[DtIdx], Log);
			}
			const FString What = FString::Printf(TEXT("A drop of %.0f cm, %s"), Ledge, Way.Key);
			AddInfo(
			    FString::Printf(TEXT("%s: %d stops, a sole moves in %d frames (%s), %.1f cm over its ground at most "
			                         "(%s), hips down %.1f cm, stretch %.3f, legs crossed by %.1f cm"),
			                    *What, Log.Stops, Log.Steps, *Log.StepWhere, Log.GapCm, *Log.GapWhere, Log.HipCm,
			                    Log.StretchCm, Log.CrossedCm));
			TestTrue(What + TEXT(": her legs do not cross"), Log.CrossedCm <= 3.0);
			TestEqual(What + TEXT(": a second after the stop no foot moves"), Log.Steps, 0);
			TestTrue(What + TEXT(": no sole hangs in the air"), Log.GapCm <= 3.0);
			TestTrue(What + TEXT(": the hips stay in their limits"), Log.HipCm <= GMostHipDropCm);
			TestTrue(What + TEXT(": no leg stretches and no knee turns back"),
			         Log.StretchCm < 0.05 && Log.KneeCm <= 0.0);
		}
	}
	return true;
}

namespace
{
constexpr double GPierCm = 200.0;        // Down to the water. No search finds ground there
constexpr double GMostStrikeOutCm = 1.0; // Of the ball of the foot, past the rim. The toes may look over it
constexpr double GMostDownCm = 2.0;
constexpr double GMostHipOffCm = 4.0; // Of the hips from over the feet, against how she stands on level ground
constexpr double GMostKneeOffDeg = 8.0;
constexpr double GMostHeelUpDeg = 3.0;

/** How she stands: hips against ankles, the knees and the soles. */
struct FStance
{
	double HipAheadCm = 0.0;
	double KneeDeg = 0.0; // The more bent of the two
	double HipCm = 0.0;
	double PitchDeg = 0.0;
	double BallX = -UE_BIG_NUMBER; // The foremost of both, in the world

	explicit FStance(const FHeroBench& Bench)
	{
		const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
		const FTransform& World = Bench.Core.GetInput().ComponentToWorld;
		const FVector Way = MurimHeroMath::YawQuat(Bench.Model.GetMotion().FacingYawDeg).GetForwardVector();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroLeg& Leg = Bench.Rig.Legs[Side];
			const FVector Hip = World.TransformPosition(Pose[Leg.Thigh].GetLocation());
			const FVector Knee = World.TransformPosition(Pose[Leg.Calf].GetLocation());
			const FVector Ankle = World.TransformPosition(Pose[Leg.Foot].GetLocation());
			const FMurimHeroPrint& Print = Bench.Core.GetResult().Prints[Side];
			HipAheadCm += 0.5 * FVector::DotProduct(Hip - Ankle, Way);
			HipCm += 0.5 * Hip.Z;
			const double Bend = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(
			    FVector::DotProduct((Knee - Hip).GetSafeNormal(), (Ankle - Knee).GetSafeNormal()), -1.0, 1.0)));
			KneeDeg = FMath::Max(KneeDeg, Bend);
			PitchDeg = FMath::Max(PitchDeg, FMath::Abs(Print.PitchDeg));
			BallX = FMath::Max(BallX, Print.BallCm.X);
		}
	}
};

/** One stop at a rim, from the key let go until she has stood for a while. */
struct FEdgeStop
{
	double YawDeg = 0.0;
	double DropCm = GPierCm;
	double PastCm = 0.0; // Where the run leaves her middle. From more than 1 cm the body is moved back
	double RunSec = 1.0; // Decides where in her stride the key is let go
	double Dt = 1.0 / 60.0;
};

/** What the movement component does with a body that rests past a rim: one planned move with a soft start and end. */
struct FBodyStepsBack
{
	static constexpr double BelowCmPerSec = 30.0;
	static constexpr double CmPerSec = 35.0;
	static constexpr double LeastSec = 0.3;
	static constexpr double InsideCm = 4.0;
	double WayCm = 0.0;
	double DoneSec = 0.0;

	explicit FBodyStepsBack(double PastCm) : WayCm(PastCm > 1.0 ? PastCm + InsideCm : 0.0) {}

	double Step(double Dt)
	{
		const double Length = FMath::Max(LeastSec, WayCm / CmPerSec);
		const double Before = FMath::SmoothStep(0.0, 1.0, DoneSec / Length);
		DoneSec += Dt;
		return WayCm * (FMath::SmoothStep(0.0, 1.0, DoneSec / Length) - Before);
	}
};

struct FEdgeLog
{
	int32 Stops = 0;
	int32 Strikes = 0;
	double OutCm = -100.0; // Of a ball that lands, past the rim
	double DownCm = 0.0;   // How far a foot reaches below the ledge
	double HipOffCm = 0.0;
	double KneeOffDeg = 0.0;
	double HipDownCm = 0.0;
	double PitchDeg = 0.0;
	double RestOutCm = -100.0;
	double SlideCm = 0.0;
	double LastStepSec = 0.0;
	double TurnDegPerSec = 0.0;
	double LevelDegPerSec = 0.0; // The same stops on level ground
	FString OutWhere = TEXT("nowhere");
	FString HipWhere = TEXT("nowhere");
	FString KneeWhere = TEXT("nowhere");
	FString SlideWhere = TEXT("nowhere");
	FString LastWhere = TEXT("nowhere");
	FString TurnWhere = TEXT("nowhere");
	double FootOff = 0.0; // The furthest a foot goes in one frame, against what it may
	FString FootWhere = TEXT("nowhere");

	static void Most(double Value, const FString& What, double& InOutMost, FString& InOutWhere)
	{
		InOutWhere = Value > InOutMost ? What : InOutWhere;
		InOutMost = FMath::Max(InOutMost, Value);
	}
};

void WatchEdgeStop(const FGaitRow& Gait, const FEdgeStop& Stop, FEdgeLog& Log)
{
	const auto Approach = [&](FHeroBench& Bench)
	{
		Bench.Model.Reset(Stop.YawDeg);
		Bench.Go(Stop.YawDeg, Gait.bSprint, Gait.bWalk);
		Bench.Run(Stop.RunSec, Stop.Dt);
		Bench.Halt();
	};
	FHeroBench Level;
	Approach(Level);
	Level.Run(1.6, Stop.Dt);
	const FStance Usual(Level);
	FHeroBench Bench;
	Bench.Floor.LedgeCm = Stop.DropCm;
	Bench.Root.X = Stop.PastCm - Level.Root.X;
	Approach(Bench);
	const FString What = FString::Printf(TEXT("%s, turned %.0f, stops %.0f cm past, run of %.2f s, %.0f fps"),
	                                     Gait.Name, Stop.YawDeg, Stop.PastCm, Stop.RunSec, 1.0 / Stop.Dt);
	bool bWas[2] = {true, true};
	FVector Last[2] = {Bench.Core.GetResult().Prints[0].BallCm, Bench.Core.GetResult().Prints[1].BallCm};
	FBodyStepsBack Back(Stop.PastCm);
	for (int32 Frame = 0; Frame * Stop.Dt < 1.6; ++Frame)
	{
		if (Bench.Model.GetMotion().SpeedCmPerSec < FBodyStepsBack::BelowCmPerSec)
		{
			Bench.Root.X -= Back.Step(Stop.Dt);
		}
		Bench.Step(Stop.Dt);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			// Only what lands after the key is let go. What stood out there before is her own affair for a moment.
			const bool bHeld = Bench.Core.ReportFoot(Side).bHeld;
			if (bHeld && !bWas[Side])
			{
				++Log.Strikes;
				const FString At = What + FString::Printf(TEXT(", %.2f s"), Frame * Stop.Dt);
				FEdgeLog::Most(Bench.Core.GetResult().Prints[Side].BallCm.X, At, Log.OutCm, Log.OutWhere);
				FEdgeLog::Most(Frame * Stop.Dt - Back.WayCm / FBodyStepsBack::CmPerSec, At, Log.LastStepSec,
				               Log.LastWhere);
			}
			bWas[Side] = bHeld;
			const FVector Ball = Bench.Core.GetResult().Prints[Side].BallCm;
			const double Allowed = GFootWayCm + (Gait.bWalk ? 700.0 : Gait.bSprint ? 1700.0 : 1000.0) * Stop.Dt;
			const double Went = FVector::Dist(Ball, Last[Side]);
			FEdgeLog::Most(Went / Allowed, What + FString::Printf(TEXT(", %.1f cm at %.2f s"), Went, Frame * Stop.Dt),
			               Log.FootOff, Log.FootWhere);
			Last[Side] = Ball;
			// The stride she was in may have been on its way down. It has this long to come up again.
			const double Down = Frame * Stop.Dt > 0.3 ? -Bench.Core.GetResult().Prints[Side].BallCm.Z : 0.0;
			Log.DownCm = FMath::Max(Log.DownCm, Down);
		}
	}
	const FStance Now(Bench);
	FEdgeLog::Most(FMath::Abs(Now.HipAheadCm - Usual.HipAheadCm), What, Log.HipOffCm, Log.HipWhere);
	FEdgeLog::Most(Now.KneeDeg - Usual.KneeDeg, What, Log.KneeOffDeg, Log.KneeWhere);
	FEdgeLog::Most(Bench.Drift(), What, Log.SlideCm, Log.SlideWhere);
	Log.HipDownCm = FMath::Max(Log.HipDownCm, Usual.HipCm - Now.HipCm);
	Log.PitchDeg = FMath::Max(Log.PitchDeg, Now.PitchDeg);
	Log.RestOutCm = FMath::Max(Log.RestOutCm, Now.BallX);
	Log.LevelDegPerSec = FMath::Max(Log.LevelDegPerSec, Level.WorstTurnDegPerSec);
	FEdgeLog::Most(Bench.WorstTurnDegPerSec, Bench.WorstBone.ToString() + TEXT(", ") + What, Log.TurnDegPerSec,
	               Log.TurnWhere);
	++Log.Stops;
}

void CheckEdge(FAutomationTestBase& Test, const FEdgeLog& Log, const FString& What)
{
	Test.AddInfo(FString::Printf(
	    TEXT(
	        "%s: %d stops, %d strikes, a ball lands %.1f cm past the rim (%s) and reaches %.1f below it, at rest %.1f, "
	        "hips %.1f cm off (%s), %.1f lower, knees %.1f deg more bent (%s), soles %.1f deg, "
	        "slide %.2f cm (%s), last step %.2f s after the body (%s), joints %.0f deg/s (%s), "
	        "on level ground %.0f, a foot goes %.2f of what it may in a frame (%s)"),
	    *What, Log.Stops, Log.Strikes, Log.OutCm, *Log.OutWhere, Log.DownCm, Log.RestOutCm, Log.HipOffCm, *Log.HipWhere,
	    Log.HipDownCm, Log.KneeOffDeg, *Log.KneeWhere, Log.PitchDeg, Log.SlideCm, *Log.SlideWhere, Log.LastStepSec,
	    *Log.LastWhere, Log.TurnDegPerSec, *Log.TurnWhere, Log.LevelDegPerSec, Log.FootOff, *Log.FootWhere));
	Test.TestTrue(What + TEXT(": there are strikes to judge"), Log.Strikes >= Log.Stops);
	Test.TestTrue(What + TEXT(": no foot comes down on air"), Log.OutCm <= GMostStrikeOutCm);
	Test.TestTrue(What + TEXT(": no foot reaches down for the ground below"), Log.DownCm <= GMostDownCm);
	Test.TestTrue(What + TEXT(": both feet rest on the ledge"), Log.RestOutCm <= GMostStrikeOutCm);
	Test.TestTrue(What + TEXT(": her hips are over her feet"), Log.HipOffCm <= GMostHipOffCm);
	Test.TestTrue(What + TEXT(": she stands upright"), Log.KneeOffDeg <= GMostKneeOffDeg);
	Test.TestTrue(What + TEXT(": both feet are flat"), Log.PitchDeg <= GMostHeelUpDeg);
	Test.TestTrue(What + TEXT(": no planted sole slides"), Log.SlideCm <= GMaxDriftCm);
	Test.TestTrue(What + TEXT(": no foot jumps from one place to another"), Log.FootOff <= 1.0);
	Test.TestTrue(What + TEXT(": no joint is flung"), Log.TurnDegPerSec < GMaxJointDegPerSec);
}
} // namespace

/** T-ENG-48: she stops at the open end of a pier. Every foot comes down on it, and there she stands upright. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimEdgeTest, "Murim.Runtime.HeroAnim.StopAtAnEdge", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimEdgeTest::RunTest(const FString&)
{
	constexpr double Past[] = {1.0, 8.0, 14.0, 22.0, 31.0};
	for (const FGaitRow& Gait : GGaits)
	{
		for (const double Yaw : {0.0, 40.0})
		{
			FEdgeLog Log;
			const int32 EdgeRuns = Yaw == 0.0 ? 3 : 2;
			for (int32 Run = 0; Run < EdgeRuns; ++Run) // Across timesteps and both pier & 45 cm drops
			{
				const double Drop = Run % 2 == 0 ? GPierCm : 45.0;
				WatchEdgeStop(Gait, FEdgeStop{Yaw, Drop, Past[(Run * 2) % 5], 1.2 + 0.15 * Run, GTimeSteps[Run % 3]},
				              Log);
			}
			if (Gait.bWalk)
			{
				// Releasing the key just as the landing changes clips used to carry the foot past a low rim.
				const double PastCm = Yaw == 0.0 ? 31.0 : 22.0;
				const double ReleaseSec = Yaw == 0.0 ? 1.515 : 1.305;
				WatchEdgeStop(Gait, FEdgeStop{Yaw, 45.0, PastCm, ReleaseSec, 1.0 / 30.0}, Log);
			}
			CheckEdge(*this, Log, FString::Printf(TEXT("%s turned %.0f"), Gait.Name, Yaw));
		}
	}
	// A walk whose front foot has just reached down for the ground below as she lets the key go.
	FEdgeLog Low;
	for (int32 Run = 0; Run < 4; ++Run)
	{
		const double Drop = 33.0 + 6.0 * (Run % 3);
		const double Out = 10.0 + 7.0 * (Run % 4);
		WatchEdgeStop(GGaits[0], FEdgeStop{0.0, Drop, Out, 1.2 + 0.14 * Run, Run % 2 == 0 ? 1.0 / 60.0 : 1.0 / 144.0},
		              Low);
	}
	CheckEdge(*this, Low, TEXT("Walk over a low rim"));
	return true;
}

namespace
{
constexpr double GTestLeastStepCm = 3.0; // A step at rest that ends nearer than this, and turned less, was for nothing
constexpr double GTestLeastStepDeg = 5.0;
constexpr double GMostFlatCm = 1.5; // Along the ground before a leaving foot is 2 cm up. The rule for a drag is 3

/** The steps she takes after a stop. Up first and then across, and none for nothing. */
struct FRestStepLog
{
	int32 Steps = 0;
	int32 Needless = 0;
	double FlatCm = 0.0;
	FString NeedlessWhere = TEXT("nowhere");
	FString FlatWhere = TEXT("nowhere");

	void Begin(const FHeroBench& Bench)
	{
		for (int32 Side = 0; Side < 2; ++Side)
		{
			Feet[Side] = FFoot{};
			Stood(Feet[Side], Bench.Core.GetResult().Prints[Side]);
			Feet[Side].bUp = !Bench.Core.ReportFoot(Side).bHeld;
			Feet[Side].bKnown = !Feet[Side].bUp;
		}
	}
	void Add(const FHeroBench& Bench, const FString& What)
	{
		const bool bRests = Bench.Model.GetMotion().Phase == EMurimHeroPhase::Idle;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FFoot& Foot = Feet[Side];
			const FMurimHeroPrint& Now = Bench.Core.GetResult().Prints[Side];
			// Over what is under it now, or over where it stood if that is higher.
			const double Height = Now.BallCm.Z - FMath::Max(Bench.Floor.HeightAt(Now.BallCm.X), Foot.At.BallCm.Z);
			const double Gone = FVector::Dist2D(Now.BallCm, Foot.At.BallCm);
			if (!Foot.bUp && bRests && Foot.bKnown && Height < GStepClearCm)
			{
				FlatWhere = Gone > FlatCm ? What : FlatWhere;
				FlatCm = FMath::Max(FlatCm, Gone);
			}
			Foot.bUp |= Height >= GStepClearCm;
			if (Foot.bUp && Bench.Core.ReportFoot(Side).bHeld)
			{
				const double Turned = FMath::Abs(FRotator::NormalizeAxis(Now.YawDeg - Foot.At.YawDeg));
				const bool bCounts = Foot.bKnown && bRests;
				const bool bNeedless = bCounts && Gone < GTestLeastStepCm && Turned < GTestLeastStepDeg;
				Steps += bCounts ? 1 : 0;
				Needless += bNeedless ? 1 : 0;
				NeedlessWhere = bNeedless ? What : NeedlessWhere;
				Stood(Foot, Now);
			}
		}
	}

private:
	struct FFoot
	{
		FMurimHeroPrint At;
		bool bUp = false;
		bool bKnown = true; // Where it stood before
	};
	static void Stood(FFoot& Foot, const FMurimHeroPrint& Print)
	{
		Foot = FFoot{};
		Foot.At = Print;
	}

	FFoot Feet[2];
};

/** Walks, turns and stops, on level ground or at a ledge, and stands until settled. */
void WatchRestSteps(FHeroBench& Bench, double Dt, const FString& What, FRestStepLog& Log)
{
	Bench.Halt();
	bool bBegun = false;
	for (int32 Frame = 0; Frame * Dt < 1.6; ++Frame)
	{
		Bench.Step(Dt);
		if (!bBegun && Bench.Model.GetMotion().Phase == EMurimHeroPhase::Idle)
		{
			Log.Begin(Bench);
			bBegun = true;
		}
		else if (bBegun)
		{
			Log.Add(Bench, FString::Printf(TEXT("%s, %.2f s after the stop"), *What, Frame * Dt));
		}
	}
}
} // namespace

namespace
{
/** Turns on the spot on a top too narrow for two feet, and counts the frames in which a foot steps long after. */
int32 StepsOnTop(double TopCm, bool bPost, const FVector2D& TurnAndOff, double Dt)
{
	FHeroBench Bench;
	Bench.Root.X = TurnAndOff.Y;
	Bench.Floor.TopCm = TopCm;
	Bench.Floor.bPost = bPost;
	Bench.Run(0.5, Dt);
	FMurimHeroMotion Motion = Bench.Model.GetMotion();
	int32 Moves = 0;
	FVector Last[2];
	for (int32 Frame = 0; Frame * Dt < 2.6; ++Frame)
	{
		const double Sec = Frame * Dt;
		Motion.FacingYawDeg = TurnAndOff.X * FMath::Min(1.0, Sec / 0.6);
		Bench.Pose(Motion, Dt);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FVector Sole = Bench.Core.ReportFoot(Side).SoleCm;
			Moves += Sec > 1.8 && FVector::Dist(Sole, Last[Side]) > 0.5 ? 1 : 0;
			Last[Side] = Sole;
		}
	}
	return Moves;
}
} // namespace

/** T-ENG-48: a closing step at rest goes up first and then across, and she takes none that ends where it began. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimRestStepTest, "Murim.Runtime.HeroAnim.StepsAtRest",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimRestStepTest::RunTest(const FString&)
{
	for (const double Dt : GTimeSteps)
	{
		const bool bLowRate = Dt > 0.02;
		const FString At = FString::Printf(TEXT(" at %.0f fps"), 1.0 / Dt);
		FRestStepLog Level;
		const int32 LevelRuns = bLowRate ? 3 : 2;
		for (const FGaitRow& Gait : GGaits)
		{
			for (const double Turn : {0.0, 90.0, 180.0})
			{
				for (int32 Run = 0; Run < LevelRuns; ++Run) // From another point of the stride each time
				{
					FHeroBench Bench;
					Bench.Floor.PavingCm = Run % 2 == 0 ? 0.0 : 1.0;
					Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
					Bench.Run(1.0, Dt);
					Bench.Go(Turn, Gait.bSprint, Gait.bWalk);
					Bench.Run(0.8 + 0.14 * Run, Dt);
					WatchRestSteps(Bench, Dt, FString::Printf(TEXT("%s turning %.0f, run %d"), Gait.Name, Turn, Run),
					               Level);
				}
			}
		}
		FRestStepLog Ledge;
		for (const double Yaw : {0.0, 45.0, 90.0, -90.0, 180.0})
		{
			for (const int32 Past : {-10, -2, 6, 10})
			{
				FHeroBench Bench;
				Bench.Floor.LedgeCm = 45.0;
				Bench.Model.Reset(Yaw);
				const FVector Way = MurimHeroMath::YawQuat(Yaw).GetForwardVector();
				Bench.Root = FVector(Past, 0.0, 0.0) - Way * 85.0;
				Bench.Go(Yaw, false, true);
				for (int32 Frame = 0;
				     Frame < 600 && FVector::DotProduct(FVector(Past, 0.0, 0.0) - Bench.Root, Way) > 14.0; ++Frame)
				{
					Bench.Step(Dt);
				}
				WatchRestSteps(Bench, Dt, FString::Printf(TEXT("turned %.0f, %d past the edge"), Yaw, Past), Ledge);
			}
		}
		for (const TPair<const TCHAR*, const FRestStepLog*>& Row :
		     {TPair<const TCHAR*, const FRestStepLog*>(TEXT("Level ground"), &Level),
		      TPair<const TCHAR*, const FRestStepLog*>(TEXT("At a ledge"), &Ledge)})
		{
			const FString What = Row.Key + At;
			const FRestStepLog& Log = *Row.Value;
			AddInfo(FString::Printf(TEXT("%s: %d steps at rest, %d of them for nothing (%s), %.2f cm along the ground "
			                             "before one is up (%s)"),
			                        *What, Log.Steps, Log.Needless, *Log.NeedlessWhere, Log.FlatCm, *Log.FlatWhere));
			TestTrue(What + TEXT(": there are steps to judge"), Log.Steps >= 5);
			TestEqual(What + TEXT(": no step ends where it began"), Log.Needless, 0);
			TestTrue(What + TEXT(": a foot goes up before it goes across"), Log.FlatCm <= GMostFlatCm);
		}
	}
	// Where there is no place for a foot at all she has to accept it, and not try again for ever.
	for (const bool bPost : {false, true})
	{
		for (const double TopCm : {8.0, 14.0, 24.0})
		{
			int32 Restless = 0;
			int32 Cases = 0;
			for (const double Turn : {-180.0, 90.0})
			{
				for (const double Off : {-8.0, 8.0})
				{
					const double Dt = GTimeSteps[Cases++ % 3];
					Restless += StepsOnTop(TopCm, bPost, FVector2D(Turn, Off), Dt) > 0 ? 1 : 0;
				}
			}
			const FString What = FString::Printf(TEXT("A %s %.0f cm wide"), bPost ? TEXT("post") : TEXT("wall"), TopCm);
			AddInfo(FString::Printf(TEXT("%s: a foot still steps in %d of %d cases"), *What, Restless, Cases));
			TestEqual(What + TEXT(": her feet come to rest"), Restless, 0);
		}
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
		const int32 Cuts = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5) ? 50 : 25;
		FHeroBench Bench;
		FRandomStream Random(77);
		for (int32 Turn = 0; Turn < Cuts; ++Turn)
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
		const FString What = FString::Printf(TEXT("%d cuts at %.0f fps"), Cuts, 1.0 / Dt);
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

namespace
{
constexpr double GNearGroundCm = 2.0;
constexpr double GStandJumpCmPerSec2 = 980.0;

struct FTakeOffLog
{
	int32 Starts[2] = {};
	int32 Samples[2] = {};
	double WorstCm = 0.0;
	bool bAllJumped = true;
};

/** From the last grounded pose until the foot clears the floor. Include the first frame of the jump. */
void SlideAtTakeOff(FHeroBench& Bench, double Dt, FTakeOffLog& Log)
{
	const auto Toes = [](const FMurimHeroPrint& Print)
	{ return Print.BallCm + MurimHeroMath::YawQuat(Print.YawDeg).GetForwardVector() * FMurimHeroRig::ToeAheadCm; };
	const auto& Prints = Bench.Core.GetResult().Prints;
	const FMurimHeroPrint From[2] = {Prints[0], Prints[1]};
	bool bLow[2];
	for (int32 Side = 0; Side < 2; ++Side)
	{
		bLow[Side] = Bench.Core.ReportFoot(Side).bHeld && From[Side].BallCm.Z < GNearGroundCm;
		Log.Starts[Side] += bLow[Side] ? 1 : 0;
	}
	Bench.Intent.bJumpPressed = true;
	for (int32 Frame = 0; Frame * Dt < 0.3; ++Frame)
	{
		Bench.Step(Dt);
		Log.bAllJumped &= Frame > 0 || Bench.Model.GetMotion().bJumpStarted;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroPrint& Print = Bench.Core.GetResult().Prints[Side];
			bLow[Side] &= Print.BallCm.Z < GNearGroundCm;
			if (bLow[Side])
			{
				++Log.Samples[Side];
				Log.WorstCm = FMath::Max3(Log.WorstCm, FVector::Dist2D(Print.BallCm, From[Side].BallCm),
				                          FVector::Dist2D(Toes(Print), Toes(From[Side])));
			}
		}
	}
}

/** How deep the hips go after a drop from this height, and how long until she stands up again. */
FVector2D DepthOfLanding(double DropCm, double Dt)
{
	FHeroBench Bench;
	Bench.Run(0.5, Dt);
	const auto HipCm = [&Bench]() { return Bench.Core.GetPoser().GetComponent()[Bench.Rig.Pelvis].GetLocation().Z; };
	const double Usual = HipCm();
	FMurimHeroMotion Motion = Bench.Model.GetMotion();
	const double FallSec = FMath::Sqrt(2.0 * DropCm / GStandJumpCmPerSec2);
	Motion.bGrounded = false;
	Motion.Phase = EMurimHeroPhase::Fall;
	for (double Sec = 0.0; Sec < FallSec; Sec += Dt)
	{
		Motion.AirTimeSec = Sec;
		Motion.VerticalCmPerSec = -GStandJumpCmPerSec2 * Sec;
		Bench.Root.Z = DropCm - 0.5 * GStandJumpCmPerSec2 * Sec * Sec;
		Bench.Pose(Motion, Dt);
	}
	Bench.Root.Z = 0.0;
	Motion.bGrounded = true;
	Motion.VerticalCmPerSec = 0.0;
	Motion.LandSpeedCmPerSec = GStandJumpCmPerSec2 * FallSec;
	FVector2D DeepAndUp = FVector2D::ZeroVector;
	for (int32 Frame = 0; Frame * Dt < 1.2; ++Frame)
	{
		const double Sec = Frame * Dt;
		Motion.Phase = Sec < 0.16 ? EMurimHeroPhase::Land : EMurimHeroPhase::Idle;
		Motion.PhaseAlpha = Sec < 0.16 ? Sec / 0.16 : 0.0;
		Bench.Pose(Motion, Dt);
		const double Down = Usual - HipCm();
		DeepAndUp.X = FMath::Max(DeepAndUp.X, Down);
		DeepAndUp.Y = Down > 2.0 ? Sec : DeepAndUp.Y;
	}
	return DeepAndUp;
}
} // namespace

/** T-ENG-49: she leaves the ground without sliding along it, and sinks as deep as the drop was high. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimJumpTest, "Murim.Runtime.HeroAnim.JumpAndLand", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimJumpTest::RunTest(const FString&)
{
	for (const double Dt : GTimeSteps)
	{
		const FString At = FString::Printf(TEXT(" at %.0f fps"), 1.0 / Dt);
		FHeroBench Standing;
		Standing.Run(1.0, Dt);
		const auto Check = [this, Dt, &At](const FString& Name, const FTakeOffLog& Log)
		{
			const FString What = Name + At;
			TestTrue(What + TEXT(": each press launches a jump"), Log.bAllJumped);
			TestTrue(What + TEXT(": both feet push off"), Log.Starts[0] > 0 && Log.Starts[1] > 0);
			// At a lower rate a foot can already be clear on the first frame after the press.
			if (Dt <= 1.0 / 120.0)
			{
				TestTrue(What + TEXT(": both feet measured after launch"), Log.Samples[0] > 0 && Log.Samples[1] > 0);
			}
			if (Log.Samples[0] + Log.Samples[1] > 0)
			{
				AddInfo(FString::Printf(TEXT("%s: %d left, %d right samples, worst slide %.2f cm"), *What,
				                        Log.Samples[0], Log.Samples[1], Log.WorstCm));
				TestTrue(What + TEXT(": no foot slides as she jumps"), Log.WorstCm <= GMaxDriftCm);
			}
			else
			{
				AddInfo(What + TEXT(": both feet clear on the first frame, no slide sample"));
			}
		};
		FTakeOffLog Stand;
		SlideAtTakeOff(Standing, Dt, Stand);
		Check(TEXT("Stand"), Stand);
		for (const FGaitRow& Gait : GGaits)
		{
			FTakeOffLog Log;
			const auto JumpAfter = [&](double Seconds)
			{
				FHeroBench Bench;
				Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
				Bench.Run(Seconds, Dt);
				SlideAtTakeOff(Bench, Dt, Log);
			};
			JumpAfter(0.9);
			if (FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5))
			{
				JumpAfter(1.05);
			}
			// Sample throughout the shorter jog stance, including both toe-offs.
			constexpr int32 Runs = 24;
			for (int32 Run = 0; Run < Runs; ++Run)
			{
				JumpAfter(1.5 + Run * 2.0 / Gait.StepsPerSec / Runs);
			}
			// Keep the exact late push-offs that exposed a slide on each side.
			for (const int32 Tick : {4, 37, 41, 42, 44, 46})
			{
				JumpAfter(1.5 + Tick / 120.0);
			}
			Check(Gait.Name, Log);
		}
		const FVector2D Step = DepthOfLanding(30.0, Dt);
		const FVector2D Jump = DepthOfLanding(55.0, Dt);
		const FVector2D High = DepthOfLanding(300.0, Dt);
		AddInfo(FString::Printf(TEXT("Landing%s: 30 cm sinks %.1f cm, up after %.2f s; 55 cm %.1f, %.2f; 300 cm %.1f, "
		                             "%.2f"),
		                        *At, Step.X, Step.Y, Jump.X, Jump.Y, High.X, High.Y));
		TestTrue(TEXT("A small drop hardly bends her knees") + At, Step.X < 0.6 * Jump.X);
		TestTrue(TEXT("A high one does no less than a jump") + At, High.X > Jump.X - 1.0);
	}
	return true;
}

/**
 * T-ENG-49: from a run she takes off as in one long stride. The foot that is down pushes, the same clip carries her
 * until she lands, and she comes down on the other foot, which her run then goes on from.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimLeapTest, "Murim.Runtime.HeroAnim.LeapsInStride",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimLeapTest::RunTest(const FString&)
{
	constexpr double Dt = 1.0 / 60.0;
	constexpr int32 Runs = 16;
	for (const FGaitRow& Gait : GGaits)
	{
		if (Gait.bWalk)
		{
			continue;
		}
		int32 Off[2] = {0, 0};
		for (int32 Run = 0; Run < Runs; ++Run)
		{
			const FString At = FString::Printf(TEXT(", %s, %d of %d through the stride"), Gait.Name, Run, Runs);
			FHeroBench Bench;
			Bench.Go(0.0, Gait.bSprint, false);
			Bench.Run(2.0 + Run * 2.0 / Gait.StepsPerSec / Runs, Dt);
			Bench.Intent.bJumpPressed = true;
			Bench.Step(Dt);
			const auto Playing = [&Bench]() { return Bench.Core.GetInput().Score.Samples[0].Clip; };
			const EMurimHeroClip Leap = Playing();
			TestTrue(TEXT("She leaps like a runner") + At,
			         Leap == EMurimHeroClip::JumpRunL || Leap == EMurimHeroClip::JumpRunR);
			const int32 Push = Leap == EMurimHeroClip::JumpRunL ? 0 : 1;
			++Off[Push];
			bool bHeld = true;
			for (int32 Frame = 0; Frame < 60 && !Bench.Model.GetMotion().bGrounded; ++Frame)
			{
				bHeld &= Playing() == Leap;
				Bench.Step(Dt);
			}
			TestTrue(TEXT("One clip carries her through the air") + At, bHeld);
			int32 First = INDEX_NONE;
			for (int32 Frame = 0; Frame < 20 && First == INDEX_NONE; ++Frame)
			{
				const FMurimHeroPoseResult& Result = Bench.Core.GetResult();
				First = Result.bPlanted[0] ? 0 : Result.bPlanted[1] ? 1 : INDEX_NONE;
				Bench.Step(Dt);
			}
			TestEqual(TEXT("She comes down on the other foot") + At, First, 1 - Push);
		}
		TestTrue(TEXT("Either foot pushes off"), Off[0] > Runs / 4 && Off[1] > Runs / 4);
	}
	return true;
}

namespace
{
/** Runs on and counts how often another clip leads. */
int32 ChangesOfClip(FHeroBench& Bench, double Seconds, double Dt)
{
	const auto Leads = [&Bench] { return Bench.Core.GetInput().Score.Samples[0].Clip; };
	int32 Changes = 0;
	EMurimHeroClip Last = Leads();
	for (int32 Frame = 0; Frame < FMath::RoundToInt32(Seconds / Dt); ++Frame)
	{
		Bench.Step(Dt);
		Changes += Leads() != Last ? 1 : 0;
		Last = Leads();
	}
	return Changes;
}
} // namespace

/** T-ENG-49: with the key let go in the air she lands on a braking foot, closes with the other one and stands. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimLandToRestTest, "Murim.Runtime.HeroAnim.LandsAndStops",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimLandToRestTest::RunTest(const FString&)
{
	constexpr int32 Runs = 8;
	for (const double Dt : GTimeSteps)
	{
		for (const FGaitRow& Gait : GGaits)
		{
			if (Gait.bWalk)
			{
				continue;
			}
			for (int32 Run = 0; Run < Runs; ++Run)
			{
				const FString At = FString::Printf(TEXT(", %s, %d of %d through the stride, %.0f fps"), Gait.Name, Run,
				                                   Runs, 1.0 / Dt);
				FHeroBench Bench;
				Bench.Go(0.0, Gait.bSprint, false);
				Bench.Run(2.0 + Run * 2.0 / Gait.StepsPerSec / Runs, Dt);
				Bench.Intent.bJumpPressed = true;
				Bench.Run(0.3, Dt);
				Bench.Halt();
				Bench.Run(0.2, Dt);
				while (!Bench.Model.GetMotion().bGrounded)
				{
					Bench.Step(Dt);
				}
				Bench.Run(0.05, Dt);
				const FMurimHeroClipFact& Fact = Bench.Core.Clips.Fact(Bench.Core.GetInput().Score.Samples[0].Clip);
				TestTrue(TEXT("The run is over, not held still") + At, Fact.SpeedCmPerSec <= 0.0);
				Bench.ClearLog();
				const int32 Changes = ChangesOfClip(Bench, 1.6, Dt);
				TestTrue(FString::Printf(TEXT("The braking clip plays to its end, not %d changes"), Changes) + At,
				         Changes <= 1);
				const int32 Strikes = Bench.Feet[0].Strikes + Bench.Feet[1].Strikes;
				TestTrue(FString::Printf(TEXT("She stands after one closing step, not %d"), Strikes - 2) + At,
				         Strikes <= 3);
				TestTrue(TEXT("Both feet stand") + At,
				         Bench.Core.GetResult().bPlanted[0] && Bench.Core.GetResult().bPlanted[1]);
				TestTrue(TEXT("No planted foot slides") + At, Bench.Drift() <= GMaxDriftCm);
			}
		}
		// From a run just begun she lands so slowly that she is all but at rest before the landing is over.
		for (const double RunUpSec : {0.10, 0.12, 0.14, 0.16, 0.18})
		{
			FHeroBench Bench;
			Bench.Go(0.0, false, false);
			Bench.Run(RunUpSec, Dt);
			Bench.Intent.bJumpPressed = true;
			Bench.Step(Dt);
			Bench.Halt();
			while (!Bench.Model.GetMotion().bGrounded)
			{
				Bench.Step(Dt);
			}
			const double Speed = Bench.Model.GetMotion().SpeedCmPerSec;
			const int32 Changes = ChangesOfClip(Bench, 1.6, Dt);
			TestTrue(FString::Printf(TEXT("A landing at %.0f cm/s changes its clip %d times, %.0f fps"), Speed, Changes,
			                         1.0 / Dt),
			         Changes <= 1);
		}
	}
	return true;
}

/** T-ENG-49: hopping off furniture is a small two-footed jump and a landing, though the body is carried along. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHopTest, "Murim.Runtime.HeroAnim.HopOffFurniture",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHopTest::RunTest(const FString&)
{
	constexpr double Dt = 1.0 / 60.0;
	constexpr double HopSec = 0.5;
	constexpr double FromCm = 45.0; // A stool
	FHeroBench Bench;
	Bench.Run(1.0, Dt);
	Bench.ClearLog();
	bool bRunningJump = false;
	bool bFell = false;
	const auto Playing = [&Bench](EMurimHeroClip Clip)
	{ return Bench.Core.GetInput().Score.Samples[0].Clip == Bench.Core.Clips.Resolve(Clip); };
	const FVector From = Bench.Root + FVector(0.0, 0.0, FromCm);
	FMurimHeroMotion Motion = Bench.Model.GetMotion();
	Bench.bHop = true;
	Motion.bGrounded = false;
	Motion.SpeedCmPerSec = 250.0; // Carried faster than a standing jump would be
	Motion.VelocityCmPerSec = FMurimVec2{250.0, 0.0};
	Motion.Gait = EMurimHeroGait::Jog;
	for (double Sec = Dt; Sec < HopSec; Sec += Dt)
	{
		const double Share = Sec / HopSec;
		const double Next = FMath::Min(1.0, Share + Dt / HopSec);
		const auto Up = [](double S) { return FromCm * (1.0 - S) + 4.0 * 25.0 * S * (1.0 - S); };
		Motion.VerticalCmPerSec = (Up(Next) - Up(Share)) / Dt;
		Motion.Phase = Motion.VerticalCmPerSec > 0.0 ? EMurimHeroPhase::Rise : EMurimHeroPhase::Fall;
		Motion.AirTimeSec = Sec;
		Bench.Root = From + FVector(250.0 * Sec, 0.0, Up(Share) - FromCm);
		Bench.Pose(Motion, Dt);
		bRunningJump |= Bench.Core.Clips.Has(EMurimHeroClip::JumpRiseStand) &&
		                (Playing(EMurimHeroClip::JumpRunL) || Playing(EMurimHeroClip::JumpRunR));
		bFell |= Playing(EMurimHeroClip::Fall);
	}
	TestFalse(TEXT("She does not leap off like a runner"), bRunningJump);
	TestTrue(TEXT("She comes down through the fall"), bFell);
	Bench.bHop = false;
	Bench.Root.Z = 0.0;
	Motion.bGrounded = true;
	Motion.VerticalCmPerSec = 0.0;
	Motion.LandSpeedCmPerSec = 300.0;
	int32 FramesToStand = 0;
	for (int32 Frame = 0; Frame < 60; ++Frame)
	{
		const bool bLanding = Frame * Dt < 0.16;
		Motion.Phase = bLanding ? EMurimHeroPhase::Land : EMurimHeroPhase::Idle;
		Motion.PhaseAlpha = bLanding ? Frame * Dt / 0.16 : 0.0;
		Motion.Gait = bLanding ? EMurimHeroGait::Jog : EMurimHeroGait::Idle;
		Motion.SpeedCmPerSec = bLanding ? 100.0 : 0.0;
		Motion.VelocityCmPerSec = FMurimVec2{};
		Bench.Pose(Motion, Dt);
		TestTrue(TEXT("The landing clip plays, not the run"), !bLanding || Playing(EMurimHeroClip::Land));
		const FMurimHeroPoseResult& Result = Bench.Core.GetResult();
		FramesToStand = FramesToStand == 0 && Result.bPlanted[0] && Result.bPlanted[1] ? Frame + 1 : FramesToStand;
	}
	AddInfo(FString::Printf(TEXT("Both feet stand %d frames after touching down, drift %.2f cm, fastest joint %.0f"),
	                        FramesToStand, Bench.Drift(), Bench.WorstTurnDegPerSec));
	TestTrue(TEXT("Both feet stand within a fifth of a second"), FramesToStand > 0 && FramesToStand <= 12);
	TestTrue(TEXT("No planted foot slides"), Bench.Drift() <= GMaxDriftCm);
	TestTrue(TEXT("No joint snaps"), Bench.WorstTurnDegPerSec < GMaxJointDegPerSec);
	return true;
}

/** T-ENG-48: a foot that cannot be reached is let go. The leg neither stretches nor folds back. */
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
/** How far the long lock of the back swings away from the way her chest carries it. */
double SwingDeg(const FMurimHeroRig& Rig, const TArray<FTransform>& Now)
{
	const int32 Top = Rig.Find(TEXT("hair_back_03"));
	const int32 Tip = Rig.Find(TEXT("hair_back_06"));
	const int32 Chest = Rig.Find(TEXT("spine_05"));
	const FQuat Turned = Now[Chest].GetRotation() * Rig.RefComponent[Chest].GetRotation().Inverse();
	const FVector Combed = (Rig.RefComponent[Tip].GetLocation() - Rig.RefComponent[Top].GetLocation()).GetSafeNormal();
	const FVector Here = (Now[Tip].GetLocation() - Now[Top].GetLocation()).GetSafeNormal();
	return FMath::RadiansToDegrees(
	    FMath::Acos(FMath::Clamp(FVector::DotProduct(Turned.RotateVector(Combed), Here), -1.0, 1.0)));
}

/** The most any two strands that are combed side by side have come apart or bunched up. The surface between tears. */
double SpreadCm(const FMurimHeroRig& Rig, const TArray<FTransform>& Now)
{
	const TCHAR* const Pairs[][2] = {{TEXT("hair_back_"), TEXT("hair_backl_")},
	                                 {TEXT("hair_back_"), TEXT("hair_backr_")},
	                                 {TEXT("hair_backl_"), TEXT("hair_backr_")}};
	double Worst = 0.0;
	for (const auto& Pair : Pairs)
	{
		for (int32 Number = 2; Number <= 5; ++Number)
		{
			const int32 A = Rig.Find(*FString::Printf(TEXT("%s%02d"), Pair[0], Number));
			const int32 B = Rig.Find(*FString::Printf(TEXT("%s%02d"), Pair[1], Number));
			const double Combed = FVector::Dist(Rig.RefComponent[A].GetLocation(), Rig.RefComponent[B].GetLocation());
			Worst = FMath::Max(Worst, FMath::Abs(FVector::Dist(Now[A].GetLocation(), Now[B].GetLocation()) - Combed));
		}
	}
	return Worst;
}
/** Her collision capsules as in PHYS_HuaYan, facing +X. They are the judge here. The solver has a body of its own. */
struct FBodyRow
{
	const TCHAR* Bone;
	const TCHAR* Part;
	FVector A;
	FVector B;
	double RadiusCm;
};

const FBodyRow GBody[] = {
    {TEXT("spine_05"), TEXT("upper back"), {0.0, -6.5, 124.0}, {0.0, 6.0, 124.0}, 7.4},
    {TEXT("spine_03"), TEXT("waist"), {1.0, -4.5, 109.0}, {1.0, 4.0, 109.0}, 8.0},
    {TEXT("pelvis"), TEXT("waist"), {1.0, -6.5, 92.0}, {1.0, 6.0, 92.0}, 9.0},
    {TEXT("neck_01"), TEXT("neck"), {-1.2, -0.3, 138.0}, {0.5, -0.3, 146.0}, 5.2},
    {TEXT("upperarm_l"), TEXT("arm"), {-1.0, -14.6, 127.0}, {-1.0, -28.0, 108.0}, 4.5},
    {TEXT("upperarm_r"), TEXT("arm"), {-1.0, 14.0, 127.0}, {-1.0, 27.4, 108.0}, 4.5},
    {TEXT("lowerarm_l"), TEXT("forearm"), {-1.0, -28.6, 107.0}, {4.0, -46.5, 82.0}, 4.2},
    {TEXT("lowerarm_r"), TEXT("forearm"), {-1.0, 28.0, 107.0}, {4.0, 46.0, 82.0}, 4.2},
};
constexpr int32 GBodyParts = 6;
const TCHAR* const GBodyNames[GBodyParts] = {TEXT("upper back"), TEXT("waist"),     TEXT("neck"),
                                             TEXT("shoulder"),   TEXT("upper arm"), TEXT("forearm")};

/** Where the loose hair is against the body: how deep in it, and how far a lock of the back has come round in front. */
struct FHairLog
{
	explicit FHairLog(const FMurimHeroRig& InRig) : Rig(InRig)
	{
		const FQuat Face = MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
		for (const FBodyRow& Row : GBody)
		{
			const FTransform& Bone = Rig.RefComponent[Rig.Find(Row.Bone)];
			Ends.Add(Bone.InverseTransformPosition(Face.RotateVector(Row.A)));
			Ends.Add(Bone.InverseTransformPosition(Face.RotateVector(Row.B)));
		}
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			if (Rig.Names[Bone].ToString().StartsWith(TEXT("hair_")))
			{
				AddLink(Bone);
			}
		}
		Combed.Init(0.0, Hair.Num() * GBodyParts);
		Measure(Rig.RefComponent, true);
	}

	void Add(const TArray<FTransform>& Pose)
	{
		++Frames;
		Measure(Pose, false);
	}

	FString ToText() const
	{
		FString Text;
		for (int32 Part = 0; Part < GBodyParts; ++Part)
		{
			Text += FString::Printf(TEXT("%s %.1f (%s), "), GBodyNames[Part], DeepestCm[Part],
			                        *DeepestBone[Part].ToString());
		}
		Text += FString::Printf(TEXT("in front %.1f cm (%s) for %.0f%% of the time"), FrontCm, *FrontBone.ToString(),
		                        100.0 * FrontFrames / FMath::Max(1, Frames));
		return Text;
	}

	double DeepestCm[GBodyParts] = {}; // Beyond where the comb already has the joint
	FName DeepestBone[GBodyParts];
	double FrontCm = -100.0; // Of the line through both shoulders. Negative stays behind it
	FName FrontBone;
	int32 FrontFrames = 0;
	int32 Frames = 0;

private:
	/** A place on a lock: at a joint, half-way to the next one, or at the free tip below the last. */
	struct FSpot
	{
		int32 Bone;
		FVector Offset;
	};

	void AddLink(int32 Bone)
	{
		const int32 Below = Rig.Parents.IndexOfByKey(Bone);
		const int32 Above = Rig.Parents[Bone];
		const FVector Here = Rig.RefComponent[Bone].GetLocation();
		// The last joint carries a tip as long as the link above it, as in the solver.
		const FVector End = Below != INDEX_NONE ? Rig.RefComponent[Below].GetLocation()
		                                        : 2.0 * Here - Rig.RefComponent[Above].GetLocation();
		const FVector Link = Rig.RefComponent[Bone].InverseTransformPosition(End);
		Hair.Add(FSpot{Bone, FVector::ZeroVector});
		Hair.Add(FSpot{Bone, Link * 0.5});
		if (Below == INDEX_NONE)
		{
			Hair.Add(FSpot{Bone, Link});
		}
	}

	void Measure(const TArray<FTransform>& Pose, bool bComb)
	{
		for (int32 Index = 0; Index < Hair.Num(); ++Index)
		{
			const FVector At = Pose[Hair[Index].Bone].TransformPosition(Hair[Index].Offset);
			for (int32 Row = 0; Row < static_cast<int32>(UE_ARRAY_COUNT(GBody)); ++Row)
			{
				const FTransform& Bone = Pose[Rig.Find(GBody[Row].Bone)];
				const FVector A = Bone.TransformPosition(Ends[Row * 2]);
				const FVector Along = Bone.TransformPosition(Ends[Row * 2 + 1]) - A;
				const double Share = FMath::Clamp(FVector::DotProduct(At - A, Along) / Along.SizeSquared(), 0.0, 1.0);
				const double Depth = GBody[Row].RadiusCm - FVector::Dist(At, A + Along * Share);
				Note(Index, PartOf(Row, Share), Depth, bComb);
			}
		}
		if (!bComb)
		{
			MeasureFront(Pose);
		}
	}

	static int32 PartOf(int32 Row, double Share)
	{
		return Row == 0 ? 0 : Row <= 2 ? 1 : Row == 3 ? 2 : Row >= 6 ? 5 : Share < 0.25 ? 3 : 4;
	}

	void Note(int32 Index, int32 Part, double Depth, bool bComb)
	{
		double& Rest = Combed[Index * GBodyParts + Part];
		if (bComb)
		{
			Rest = FMath::Max(Rest, Depth);
		}
		else if (Depth > 0.0 && Depth - Rest > DeepestCm[Part])
		{
			DeepestCm[Part] = Depth - Rest;
			DeepestBone[Part] = Rig.Names[Hair[Index].Bone];
		}
	}

	/** Seen from the chest, so that a lean or a twist of the whole body does not count. */
	void MeasureFront(const TArray<FTransform>& Pose)
	{
		const int32 Chest = Rig.Find(TEXT("spine_05"));
		const FTransform ToRest = Pose[Chest].Inverse() * Rig.RefComponent[Chest];
		const FVector Ahead = MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetForwardVector();
		const auto At = [&](int32 Bone, const FVector& Offset = FVector::ZeroVector)
		{ return ToRest.TransformPosition(Pose[Bone].TransformPosition(Offset)); };
		const FVector Shoulders = 0.5 * (At(Rig.UpperArms[0]) + At(Rig.UpperArms[1]));
		bool bAny = false;
		for (const FSpot& Spot : Hair)
		{
			const int32 Bone = Spot.Bone;
			const FVector Point = At(Bone, Spot.Offset);
			if (Rig.Names[Bone].ToString().StartsWith(TEXT("hair_side")) || Point.Z > Shoulders.Z)
			{
				continue; // The locks beside her face belong in front
			}
			const double Front = FVector::DotProduct(Point - Shoulders, Ahead);
			bAny |= Front > 0.0;
			if (Front > FrontCm)
			{
				FrontCm = Front;
				FrontBone = Rig.Names[Bone];
			}
		}
		FrontFrames += bAny ? 1 : 0;
	}

	const FMurimHeroRig& Rig;
	TArray<FVector> Ends;
	TArray<FSpot> Hair;
	TArray<double> Combed;
};
} // namespace

/** T-ENG-50: hair keeps its length, settles and behaves alike at every time step. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHairTest, "Murim.Runtime.HeroAnim.Hair", GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHairTest::RunTest(const FString&)
{
	TArray<double> Sway;
	for (const double Dt : GTimeSteps)
	{
		const FString At = FString::Printf(TEXT(" at %.0f fps"), 1.0 / Dt);
		FHeroBench Bench;
		const int32 Tip = Bench.Rig.Find(TEXT("hair_back_06"));
		const int32 Chest = Bench.Rig.Find(TEXT("spine_05"));
		const FVector Rest =
		    Bench.Rig.RefComponent[Tip].GetRelativeTransform(Bench.Rig.RefComponent[Chest]).GetLocation();
		double WorstSway = 0.0;
		double WorstSwingDeg = 0.0;
		double WorstSpread = 0.0;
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
				// It lies on her back, so what it does counts from there. From the head it would be mostly her neck.
				const FVector Here = Now[Tip].GetRelativeTransform(Now[Chest]).GetLocation();
				Trail.Add(Here);
				if (Trail.Num() > Span)
				{
					WorstSpeed = FMath::Max(WorstSpeed, FVector::Dist(Trail.Last(), Trail.Last(Span)) * 30.0);
				}
				Last = Here;
				WorstSway = FMath::Max(WorstSway, FVector::Dist(Here, Rest));
				WorstSwingDeg = FMath::Max(WorstSwingDeg, SwingDeg(Bench.Rig, Now));
				WorstSpread = FMath::Max(WorstSpread, SpreadCm(Bench.Rig, Now));
			}
		};
		Watch(1.0);
		TestTrue(TEXT("Hair hangs still over a still body") + At, WorstSway < 1.5);
		Bench.Wind = FVector(90.0, 90.0, 0.0);
		Bench.Go(0.0, true, false);
		Watch(1.0);
		const double RunningDeg = WorstSwingDeg;
		WorstSwingDeg = 0.0;
		Bench.Go(180.0, true, false);
		Watch(1.0);
		const double ReversingDeg = WorstSwingDeg;
		WorstSwingDeg = 0.0;
		Bench.Intent.bJumpPressed = true;
		Watch(1.0);
		Bench.Halt();
		Sway.Add(WorstSway);
		TestTrue(TEXT("Hair stays heavy in a reversal") + At, ReversingDeg < GMaxHairSwingReversingDeg);
		AddInfo(FString::Printf(
		    TEXT("Hair%s: tip sways %.1f cm, off her back by %.1f degrees running, %.1f reversing and %.1f in a jump, "
		         "fastest %.0f cm/s, length error %.4f cm"),
		    *At, WorstSway, RunningDeg, ReversingDeg, WorstSwingDeg, WorstSpeed, WorstLength));
		TestTrue(TEXT("Hair keeps its length") + At, WorstLength < 0.01);
		AddInfo(FString::Printf(TEXT("Hair%s: neighbouring strands move %.1f cm apart at most"), *At, WorstSpread));
		TestTrue(TEXT("Hair stays one mass") + At, WorstSpread < 5.0);
		TestTrue(TEXT("Hair streams behind her at a sprint") + At, RunningDeg > 22.0);
		TestTrue(TEXT("Hair moves, and stays heavy") + At,
		         WorstSway > 2.0 && FMath::Max(RunningDeg, WorstSwingDeg) < GMaxHairSwingDeg);
		TestTrue(TEXT("Hair never whips") + At, WorstSpeed < 400.0);
		Bench.Wind = FVector::ZeroVector;
		Watch(4.0);
		const double Settled = FVector::Dist(Last, Rest);
		TestTrue(TEXT("Hair comes to rest where it was combed") + At, Settled < 1.5);
	}
	TestTrue(TEXT("The sway is alike at 30 and 120 fps"), FMath::Abs(Sway[0] - Sway[2]) < 0.35 * Sway[2] + 0.5);
	return true;
}

namespace
{
void CheckHair(FAutomationTestBase& Test, const FHairLog& Log, const FString& What)
{
	Test.AddInfo(FString::Printf(TEXT("%s: hair inside her: %s"), *What, *Log.ToText()));
	Test.TestTrue(What + TEXT(": there was something to measure"), Log.Frames > 10);
	for (int32 Part = 0; Part < GBodyParts; ++Part)
	{
		Test.TestTrue(What + FString::Printf(TEXT(": no lock sinks into the %s"), GBodyNames[Part]),
		              Log.DeepestCm[Part] <= GHairInsideCm);
	}
	Test.TestTrue(What + TEXT(": the locks of the back stay behind her arms"), Log.FrontCm < 0.0);
}
} // namespace

/** T-ENG-50: loose hair against her body capsules through starts, stops, reversals and turns, in still air and wind. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHairBodyTest, "Murim.Runtime.HeroAnim.HairOnBody",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHairBodyTest::RunTest(const FString&)
{
	for (const double Dt : GTimeSteps)
	{
		const bool bCanonicalDt = FMath::IsNearlyEqual(Dt, 1.0 / 60.0, 1.0e-5);
		for (const bool bSprint : {true, false})
		{
			if (!bCanonicalDt && ((Dt > 0.02 && bSprint) || (Dt < 0.01 && !bSprint)))
			{
				continue;
			}
			FHairLog Log(HeroKit().GetRig());
			for (int32 Round = 0; Round < 2; ++Round) // Still air and wind, from distinct points of the stride
			{
				FHeroBench Bench;
				Bench.Wind = Round % 2 == 0 ? FVector::ZeroVector : FVector(90.0, 90.0, 0.0);
				const auto Watch = [&](double Seconds)
				{
					for (int32 Frame = 0; Frame < FMath::RoundToInt32(Seconds / Dt); ++Frame)
					{
						Bench.Step(Dt);
						Log.Add(Bench.Core.GetPoser().GetComponent());
					}
				};
				for (const double Yaw : {0.0, 180.0, 90.0, -90.0})
				{
					Bench.Go(Yaw, bSprint, false);
					Watch(1.0 + 0.045 * Round);
				}
				Bench.Halt();
				Watch(1.0);
				Bench.Go(135.0, bSprint, false);
				Watch(0.6);
			}
			CheckHair(*this, Log,
			          FString::Printf(TEXT("%s at %.0f fps"), bSprint ? TEXT("Sprint") : TEXT("Jog"), 1.0 / Dt));
		}
	}

	// The check itself has to fail for hair that stays stiff while her chest leans back into it.
	const FMurimHeroRig& Rig = HeroKit().GetRig();
	TArray<FTransform> Stiff = Rig.RefComponent;
	const FQuat Lean(MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetRightVector(), FMath::DegreesToRadians(-25.0));
	for (const TCHAR* Name : {TEXT("spine_03"), TEXT("spine_05"), TEXT("upperarm_l"), TEXT("upperarm_r")})
	{
		FTransform& Bone = Stiff[Rig.Find(Name)];
		const FVector Hips = Rig.RefComponent[Rig.Pelvis].GetLocation();
		Bone.SetLocation(Hips + Lean.RotateVector(Bone.GetLocation() - Hips));
		Bone.SetRotation(Lean * Bone.GetRotation());
	}
	FHairLog Caught(Rig);
	Caught.Add(Stiff);
	AddInfo(FString::Printf(TEXT("Stiff hair: %s"), *Caught.ToText()));
	TestTrue(TEXT("Stiff hair is caught inside her back"),
	         FMath::Max(Caught.DeepestCm[0], Caught.DeepestCm[1]) > GHairInsideCm);
	TestTrue(TEXT("and in front of her arms"), Caught.FrontCm > 0.0);
	return true;
}

namespace
{
constexpr double GMostHairBendDeg = 45.0; // Of one joint beyond its comb. At 70 and more the locks show as hooks
constexpr double GHairJumpCm = 2.0;       // What a point may go in one frame of any length, and on top of it
constexpr double GFastestHairCmPerSec = 300.0;
constexpr double GLeastHairReach = 0.85; // From root to tip against the comb. At 0.75 it looks a third shorter

/** The shape of every chain on its own: its length, its sharpest corner, and how far it still reaches. */
struct FLockLog
{
	explicit FLockLog(const FMurimHeroRig& InRig) : Rig(InRig)
	{
		for (const TCHAR* Name : {TEXT("hair_back"), TEXT("hair_backl"), TEXT("hair_backr"), TEXT("hair_outl"),
		                          TEXT("hair_outr"), TEXT("hair_sidel"), TEXT("hair_sider")})
		{
			FLock& Lock = Locks.AddDefaulted_GetRef();
			for (int32 Number = 1; Number <= 9; ++Number)
			{
				const int32 Bone = Rig.Find(*FString::Printf(TEXT("%s_%02d"), Name, Number));
				if (Bone != INDEX_NONE)
				{
					Lock.Bones.Add(Bone);
				}
			}
			// The last joint carries a free tip as long as the link above it, as in the solver.
			const FTransform& End = Rig.RefComponent[Lock.Bones.Last()];
			const FTransform& Above = Rig.RefComponent[Lock.Bones.Last(1)];
			Lock.Tip = End.InverseTransformVector(End.GetLocation() - Above.GetLocation());
			Lock.Combed = PointsOf(Lock, Rig.RefComponent);
		}
		Head = Rig.Head;
		Chest = Rig.Find(TEXT("spine_05"));
	}

	/** DtSec above zero also measures how far any point goes in one frame, seen from her head or her chest. */
	void Add(const TArray<FTransform>& Pose, const FString& When, double DtSec = 0.0)
	{
		for (FLock& Lock : Locks)
		{
			const TArray<FVector> Now = PointsOf(Lock, Pose);
			const FString Name = Rig.Names[Lock.Bones[0]].ToString();
			double Length = 0.0;
			double Combed = 0.0;
			for (int32 Index = 1; Index < Now.Num(); ++Index)
			{
				Length += FVector::Dist(Now[Index], Now[Index - 1]);
				Combed += FVector::Dist(Lock.Combed[Index], Lock.Combed[Index - 1]);
				if (Index + 1 < Now.Num())
				{
					const double Bend = Corner(Now, Index) - Corner(Lock.Combed, Index);
					BendWhere =
					    Bend > BendDeg ? Rig.Names[Lock.Bones[Index]].ToString() + TEXT(", ") + When : BendWhere;
					BendDeg = FMath::Max(BendDeg, Bend);
				}
			}
			LengthOff = FMath::Max(LengthOff, FMath::Abs(Length / Combed - 1.0));
			// From joint to joint. The tip would add a link that may curve, and the limit is for the joints.
			const double Reach =
			    FVector::Dist(Now[0], Now.Last(1)) / FVector::Dist(Lock.Combed[0], Lock.Combed.Last(1));
			ReachWhere = Reach < Least ? Name + TEXT(", ") + When : ReachWhere;
			Least = FMath::Min(Least, Reach);
			AddJump(Lock, Now, Pose, When, DtSec);
		}
		++Frames;
	}

	double BendDeg = 0.0;
	double Least = 10.0;
	double LengthOff = 0.0;
	double JumpCm = 0.0;  // In one frame
	double JumpOff = 0.0; // Against what a frame of that length allows. Above one it is a flip
	int32 Frames = 0;
	FString BendWhere;
	FString ReachWhere;
	FString JumpWhere;

private:
	struct FLock
	{
		TArray<int32> Bones;
		FVector Tip = FVector::ZeroVector; // From the last joint, in its own space
		TArray<FVector> Combed;
		TArray<FVector> ByHead; // A frame ago
		TArray<FVector> ByChest;
	};

	static TArray<FVector> PointsOf(const FLock& Lock, const TArray<FTransform>& Pose)
	{
		TArray<FVector> Points;
		for (const int32 Bone : Lock.Bones)
		{
			Points.Add(Pose[Bone].GetLocation());
		}
		Points.Add(Pose[Lock.Bones.Last()].TransformPosition(Lock.Tip));
		return Points;
	}
	static double Corner(const TArray<FVector>& Points, int32 Index)
	{
		const FVector Above = (Points[Index] - Points[Index - 1]).GetSafeNormal();
		const FVector Below = (Points[Index + 1] - Points[Index]).GetSafeNormal();
		return FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(Above, Below), -1.0, 1.0)));
	}
	void AddJump(FLock& Lock, const TArray<FVector>& Now, const TArray<FTransform>& Pose, const FString& When,
	             double DtSec)
	{
		TArray<FVector> ByHead;
		TArray<FVector> ByChest;
		for (const FVector& Point : Now)
		{
			ByHead.Add(Pose[Head].InverseTransformPosition(Point));
			ByChest.Add(Pose[Chest].InverseTransformPosition(Point));
		}
		for (int32 Index = 0; DtSec > 0.0 && Index < Lock.ByHead.Num(); ++Index)
		{
			const double Jump = FMath::Min(FVector::Dist(ByHead[Index], Lock.ByHead[Index]),
			                               FVector::Dist(ByChest[Index], Lock.ByChest[Index]));
			const double Off = Jump / (GHairJumpCm + GFastestHairCmPerSec * DtSec);
			JumpWhere = Off > JumpOff ? FString::Printf(TEXT("%s point %d, %s"), *Rig.Names[Lock.Bones[0]].ToString(),
			                                            Index + 1, *When)
			                          : JumpWhere;
			JumpCm = Off > JumpOff ? Jump : JumpCm;
			JumpOff = FMath::Max(JumpOff, Off);
		}
		Lock.ByHead = ByHead;
		Lock.ByChest = ByChest;
	}

	const FMurimHeroRig& Rig;
	TArray<FLock> Locks;
	int32 Head = INDEX_NONE;
	int32 Chest = INDEX_NONE;
};

/** How often the long lock comes forward after a stop, each time by more than a player would overlook. */
struct FComesForward
{
	int32 Times = 0;
	double MostCm = 0.0;

	void Add(const FMurimHeroRig& Rig, const TArray<FTransform>& Pose)
	{
		constexpr double SeenCm = 1.5;
		const int32 Chest = Rig.Find(TEXT("spine_05"));
		const int32 Tip = Rig.Find(TEXT("hair_back_06"));
		const FVector Off = Pose[Tip].GetRelativeTransform(Pose[Chest]).GetLocation() -
		                    Rig.RefComponent[Tip].GetRelativeTransform(Rig.RefComponent[Chest]).GetLocation();
		const double Now = FVector::DotProduct(Rig.RefComponent[Chest].TransformVector(Off),
		                                       MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetForwardVector());
		Lowest = Times == 0 && MostCm == 0.0 ? FMath::Min(Lowest, Now) : Lowest;
		if (!bForward)
		{
			Lowest = FMath::Min(Lowest, Now);
			bForward = Now > Lowest + SeenCm;
			Times += bForward ? 1 : 0;
			Highest = Now;
		}
		else
		{
			Highest = FMath::Max(Highest, Now);
			bForward = Now > Highest - SeenCm;
			Lowest = Now;
		}
		MostCm = FMath::Max(MostCm, Highest - Lowest);
	}

private:
	double Lowest = 1.0e6;
	double Highest = -1.0e6;
	bool bForward = false;
};

/** Her body at one moment of a move, in degrees: how far she leans forward, twists and faces, and her speed. */
struct FLeanRow
{
	double Sec;
	double Hips;
	double Waist;
	double Chest;
	double Head;
	double ChestTwist;
	double HeadTwist;
	double Facing;
	double Speed;            // Along her first way
	bool bStiffNeck = false; // The neck leans all the way with the chest, which squeezes the hair. No clip does this
};

// Read from her own clips. The clips made in code hardly lean, so with them no hair ever bunched up.
const FLeanRow GStartScript[] = {{0.008, 0, 2, 4, 0, -0, 0, 0, 13},      {0.050, 4, 8, 11, 2, 1, 1, 0, 78},
                                 {0.092, 11, 19, 26, 5, 7, 3, 0, 142},   {0.133, 15, 28, 40, 5, 16, 5, 0, 207},
                                 {0.175, 15, 31, 45, 5, 18, 5, 0, 272},  {0.217, 15, 32, 46, 4, 15, 5, 0, 336},
                                 {0.258, 17, 34, 48, 3, 10, 4, 0, 401},  {0.300, 20, 37, 51, 3, 7, 5, 0, 466},
                                 {0.342, 18, 36, 51, 3, 3, 4, 0, 530},   {0.383, 17, 32, 43, 2, -5, 3, 0, 590},
                                 {0.425, 16, 26, 35, 1, -11, 1, 0, 590}, {0.467, 13, 25, 34, 1, -9, 1, 0, 590},
                                 {0.508, 12, 26, 36, 0, 5, 0, 0, 590},   {0.550, 13, 26, 34, 0, 20, 0, 0, 590},
                                 {0.592, 16, 26, 33, 0, 25, 0, 0, 590},  {0.633, 15, 25, 32, 0, 25, 0, 0, 590},
                                 {0.675, 13, 23, 30, 0, 22, 0, 0, 590},  {0.717, 14, 24, 31, 0, 16, -0, 0, 590},
                                 {0.758, 14, 26, 36, 0, 1, -1, 0, 590}};
const FLeanRow GStopScript[] = {{0.008, 12, 25, 34, 0, 19, 0, 0, 570},      {0.050, 11, 19, 27, 0, 11, -0, 0, 472},
                                {0.092, 6, 13, 19, -0, -5, -2, 0, 374},     {0.133, -0, 2, 5, -1, -12, -4, 0, 275},
                                {0.175, -11, -10, -9, -1, -10, -7, 0, 177}, {0.217, -15, -13, -11, -1, -6, -10, 0, 79},
                                {0.258, -14, -9, -5, -0, -4, -11, 0, 0},    {0.300, -10, -2, 5, 1, -1, -10, 0, 0},
                                {0.342, -6, 3, 10, 2, 3, -9, 0, 0},         {0.383, -5, 3, 10, 2, 6, -8, 0, 0},
                                {0.425, -5, 2, 8, 2, 7, -8, 0, 0},          {0.467, -5, 1, 6, 1, 7, -7, 0, 0},
                                {0.508, -4, 1, 5, 1, 6, -7, 0, 0},          {0.550, -3, 1, 4, 1, 6, -6, 0, 0},
                                {0.592, -2, 1, 4, 0, 5, -5, 0, 0},          {0.633, -2, 2, 4, 0, 3, -4, 0, 0},
                                {0.675, -1, 2, 4, 0, 2, -3, 0, 0},          {0.717, -1, 2, 4, 0, 0, -2, 0, 0},
                                {0.758, -0, 2, 4, 1, -1, -1, 0, 0}};
const FLeanRow GTurnScript[] = {{0.008, 12, 25, 34, 0, 18, -0, 0, 570},     {0.050, 10, 19, 27, 0, 7, 8, 0, 472},
                                {0.092, -3, 1, 5, 0, 14, 46, 0, 374},       {0.133, -15, -14, -11, -0, 27, 76, 1, 275},
                                {0.175, -14, -12, -9, 0, 31, 84, 18, 177},  {0.217, -6, -2, 3, 2, 28, 83, 52, 79},
                                {0.258, 3, 11, 17, 4, 22, 78, 94, 0},       {0.300, 7, 19, 28, 5, 19, 71, 135, -47},
                                {0.342, 6, 21, 32, 5, 17, 66, 167, -111},   {0.383, 7, 23, 35, 4, 15, 61, 180, -176},
                                {0.425, 9, 24, 36, 3, 9, 46, 180, -241},    {0.467, 13, 28, 39, 2, -6, 19, 180, -305},
                                {0.508, 19, 32, 41, 1, -24, -0, 180, -370}, {0.550, 20, 33, 42, 1, -32, -5, 180, -435},
                                {0.592, 14, 29, 38, 1, -24, 1, 180, -499},  {0.633, 12, 24, 32, 1, -15, 5, 180, -564},
                                {0.675, 11, 22, 31, 0, -7, 6, 180, -590},   {0.717, 10, 24, 33, 0, 3, 5, 180, -590},
                                {0.758, 11, 25, 33, 0, 18, 3, 180, -590},   {0.800, 14, 26, 33, 0, 25, 2, 180, -590},
                                {0.842, 16, 26, 32, 0, 26, 1, 180, -590},   {0.883, 14, 24, 31, 0, 24, 1, 180, -590},
                                {0.925, 13, 23, 30, 0, 20, 0, 180, -590},   {0.967, 15, 25, 33, 0, 11, -0, 180, -590},
                                {1.008, 13, 26, 36, 0, -6, -1, 180, -590},  {1.050, 16, 27, 33, 0, -19, -1, 180, -590},
                                {1.092, 16, 27, 33, 0, -25, -1, 180, -590}};

FLeanRow RowAt(TConstArrayView<FLeanRow> Script, double Sec)
{
	int32 Next = 0;
	while (Next < Script.Num() && Script[Next].Sec <= Sec)
	{
		++Next;
	}
	if (Next == 0 || Next == Script.Num())
	{
		return Script[Next == 0 ? 0 : Next - 1];
	}
	const FLeanRow& A = Script[Next - 1];
	const FLeanRow& B = Script[Next];
	const double Share = (Sec - A.Sec) / (B.Sec - A.Sec);
	const auto Mix = [Share](double From, double To) { return FMath::Lerp(From, To, Share); };
	return FLeanRow{Sec,
	                Mix(A.Hips, B.Hips),
	                Mix(A.Waist, B.Waist),
	                Mix(A.Chest, B.Chest),
	                Mix(A.Head, B.Head),
	                Mix(A.ChestTwist, B.ChestTwist),
	                Mix(A.HeadTwist, B.HeadTwist),
	                Mix(A.Facing, B.Facing),
	                Mix(A.Speed, B.Speed)};
}

/** The reference pose, leaned and twisted like this. */
void PoseFrom(const FMurimHeroRig& Rig, const FLeanRow& Row, TArray<FTransform>& OutLocal,
              TArray<FTransform>& OutComponent)
{
	const FVector Side = MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetRightVector();
	const FVector2D Chest(Row.Chest, Row.ChestTwist);
	const FVector2D Head(Row.Head, Row.HeadTwist);
	const FVector2D Neck = Row.bStiffNeck ? Chest : Head;
	const TPair<const TCHAR*, FVector2D> Bones[] = {{TEXT("pelvis"), FVector2D(Row.Hips, 0.0)},
	                                                {TEXT("spine_03"), FVector2D(Row.Waist, 0.5 * Row.ChestTwist)},
	                                                {TEXT("spine_05"), Chest},
	                                                {TEXT("neck_01"), FMath::Lerp(Chest, Neck, 1.0 / 3.0)},
	                                                {TEXT("neck_02"), FMath::Lerp(Chest, Neck, 2.0 / 3.0)},
	                                                {TEXT("head"), Head}};
	OutLocal = Rig.RefLocal;
	OutComponent = Rig.RefComponent;
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const int32 Parent = Rig.Parents[Bone];
		OutComponent[Bone] = Parent == INDEX_NONE ? OutLocal[Bone] : OutLocal[Bone] * OutComponent[Parent];
		for (const TPair<const TCHAR*, FVector2D>& Set : Bones)
		{
			if (Parent != INDEX_NONE && Rig.Names[Bone] == FName(Set.Key))
			{
				const FQuat Lean(Side, FMath::DegreesToRadians(Set.Value.X));
				OutComponent[Bone].SetRotation(MurimHeroMath::YawQuat(Set.Value.Y) * Lean *
				                               Rig.RefComponent[Bone].GetRotation());
				OutLocal[Bone] = OutComponent[Bone].GetRelativeTransform(OutComponent[Parent]);
			}
		}
	}
}

/** Her hair through one of the scripts. The body does the same at every frame rate. */
void PlayScript(TConstArrayView<FLeanRow> Script, double Dt, FLockLog& Log, FComesForward& Forward,
                bool bStiffNeck = false)
{
	const FMurimHeroRig& Rig = HeroKit().GetRig();
	FMurimHeroHair Hair;
	Hair.Init(Rig);
	TArray<FTransform> Local;
	TArray<FTransform> Component;
	FVector Root = FVector::ZeroVector;
	for (int32 Frame = -FMath::RoundToInt32(0.5 / Dt); Frame * Dt < 1.4; ++Frame) // Half a second to settle first
	{
		FLeanRow Row = RowAt(Script, FMath::Max(0.0, Frame * Dt));
		Row.bStiffNeck = bStiffNeck;
		PoseFrom(Rig, Row, Local, Component);
		Root.X += Row.Speed * Dt;
		FMurimHeroHairInput Input;
		Input.Dt = Dt;
		Input.ComponentToWorld = FTransform(MurimHeroMath::YawQuat(Row.Facing), Root);
		Hair.Step(Rig, Input, Local, Component);
		if (Frame >= 0)
		{
			Log.Add(Component, FString::Printf(TEXT("%.2f s"), Frame * Dt), Dt);
			Forward.Add(Rig, Component);
		}
	}
}

enum class EHairMove : uint8
{
	Start,
	Stop,
	TurnRound
};

/** One start, stop or reversal at a sprint. The run before it decides where in her stride it falls. */
void WatchLocks(EHairMove Move, double RunSec, double Dt, FLockLog& Log, FComesForward& Forward)
{
	FHeroBench Bench;
	Bench.Run(0.6, Dt);
	if (Move != EHairMove::Start)
	{
		Bench.Go(0.0, true, false);
		Bench.Run(RunSec, Dt);
	}
	if (Move == EHairMove::Stop)
	{
		Bench.Halt();
	}
	else
	{
		Bench.Go(Move == EHairMove::Start ? 100.0 * RunSec : 180.0, true, false);
	}
	for (int32 Frame = 0; Frame * Dt < 1.2; ++Frame)
	{
		Bench.Step(Dt);
		const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
		Log.Add(Pose, FString::Printf(TEXT("%.2f s after a run of %.2f s"), Frame * Dt, RunSec), Frame > 0 ? Dt : 0.0);
		Forward.Add(Bench.Rig, Pose);
	}
}
} // namespace

namespace
{
void CheckLocks(FAutomationTestBase& Test, const FLockLog& Log, const FString& What, int32 Forward)
{
	Test.AddInfo(
	    FString::Printf(TEXT("%s: sharpest corner %.0f degrees beyond the comb (%s), reaches %.2f%% of its "
	                         "length (%s), length off by %.2f%%, comes forward %d times, %.1f cm in one frame (%s)"),
	                    *What, Log.BendDeg, *Log.BendWhere, 100.0 * Log.Least, *Log.ReachWhere, 100.0 * Log.LengthOff,
	                    Forward, Log.JumpCm, *Log.JumpWhere));
	Test.TestTrue(What + TEXT(": there was something to measure"), Log.Frames > 30);
	Test.TestTrue(What + TEXT(": every lock keeps its length"), Log.LengthOff < 0.02);
	Test.TestTrue(What + TEXT(": no lock folds into a hook"), Log.BendDeg <= GMostHairBendDeg);
	Test.TestTrue(What + TEXT(": the hair does not bunch up"), Log.Least >= GLeastHairReach);
	Test.TestTrue(What + TEXT(": no lock and no tip flips over"), Log.JumpOff <= 1.0);
	Test.TestTrue(What + TEXT(": after a stop it comes forward once"), Forward <= 1);
}
} // namespace

/** T-ENG-50: as she sets off, stops or turns round her hair trails, swings and settles in curves. It never bunches up.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHairStartTest, "Murim.Runtime.HeroAnim.HairAtStarts",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHairStartTest::RunTest(const FString&)
{
	struct FMove
	{
		EHairMove Move;
		const TCHAR* Name;
		TConstArrayView<FLeanRow> Script;
	};
	const FMove Moves[] = {{EHairMove::Start, TEXT("Sprint start"), GStartScript},
	                       {EHairMove::Stop, TEXT("Sprint stop"), GStopScript},
	                       {EHairMove::TurnRound, TEXT("Sprint 180"), GTurnScript}};
	for (const FMove& Move : Moves)
	{
		for (const double Fps : {30.0, 60.0, 120.0, 240.0})
		{
			const FString What = FString::Printf(TEXT("%s at %.0f fps"), Move.Name, Fps);
			FLockLog Script(HeroKit().GetRig());
			FComesForward Tip;
			PlayScript(Move.Script, 1.0 / Fps, Script, Tip);
			CheckLocks(*this, Script, What + TEXT(", her own lean"), Move.Move == EHairMove::Stop ? Tip.Times : 0);
			const bool bRunClipLocks =
			    (Move.Move == EHairMove::TurnRound) ? (Fps == 30.0 || Fps == 120.0) : (Fps == 60.0 || Fps == 240.0);
			if (bRunClipLocks)
			{
				FLockLog Clips(HeroKit().GetRig());
				int32 Forward = 0;
				const TArray<double> RunSecs =
				    FMath::IsNearlyEqual(Fps, 60.0, 1.0e-3) ? TArray<double>{1.0, 1.16} : TArray<double>{1.08};
				for (const double RunSec : RunSecs) // Stride phases across 30/60/120/240 fps
				{
					FComesForward Now;
					WatchLocks(Move.Move, RunSec, 1.0 / Fps, Clips, Now);
					Forward = FMath::Max(Forward, Now.Times);
				}
				CheckLocks(*this, Clips, What, Move.Move == EHairMove::Stop ? Forward : 0);
			}
		}
	}
	// Squeezed between neck and shoulders the hair may bend more, but it still runs down her back.
	FLockLog Squeezed(HeroKit().GetRig());
	FComesForward Ignored;
	PlayScript(GStartScript, 1.0 / 120.0, Squeezed, Ignored, true);
	AddInfo(FString::Printf(TEXT("Stiff neck: reaches %.2f%% of its length (%s)"), 100.0 * Squeezed.Least,
	                        *Squeezed.ReachWhere));
	TestTrue(TEXT("Stiff neck: no lock collapses"), Squeezed.Least > 0.8);
	return true;
}

/** T-ENG-50: a quick restart brings the face locks past the shoulder, sometimes with a reversal. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHairRestartTest, "Murim.Runtime.HeroAnim.HairAtRestarts",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHairRestartTest::RunTest(const FString&)
{
	struct FRestart
	{
		bool bSprint;
		double RunSec;
		double PauseSec;
		double Yaw;
		double Wind;
	};
	const FRestart Restarts[] = {{false, 1.6, 0.1, -178.0, 0.0},
	                             {false, 1.6, 0.4, 0.0, 0.0},
	                             {true, 1.6, 0.1, -178.0, 90.0},
	                             {true, 1.84, 0.2, 90.0, 0.0}};
	for (const FRestart& Run : Restarts)
	{
		for (const double Dt : GTimeSteps)
		{
			FHeroBench Bench;
			Bench.Wind = FVector(Run.Wind, Run.Wind, 0.0);
			Bench.Run(0.6, Dt);
			Bench.Go(0.0, Run.bSprint, false);
			Bench.Run(Run.RunSec, Dt);
			Bench.Halt();
			Bench.Run(Run.PauseSec, Dt);
			Bench.Go(Run.Yaw, Run.bSprint, false);
			FLockLog Locks(Bench.Rig);
			FHairLog Body(Bench.Rig);
			for (int32 Frame = 0; Frame * Dt < 1.1; ++Frame)
			{
				Bench.Step(Dt);
				const auto& Pose = Bench.Core.GetPoser().GetComponent();
				Locks.Add(Pose, FString::Printf(TEXT("%.2f s"), Frame * Dt), Dt);
				Body.Add(Pose);
			}
			const FString At = FString::Printf(TEXT("%s restart %.0f degrees at %.0f fps"),
			                                   Run.bSprint ? TEXT("Sprint") : TEXT("Jog"), Run.Yaw, 1.0 / Dt);
			CheckLocks(*this, Locks, At, 0);
			CheckHair(*this, Body, At);
		}
	}
	return true;
}

namespace
{
/** Where the tips of her hair are against her chest while the body moves by a fixed script, at one way of slicing time.
 */
TArray<FVector> TipsThroughMove(const TArray<double>& FrameSec, double SampleSec, int32 Samples)
{
	const FMurimHeroRig& Rig = HeroKit().GetRig();
	const int32 Tips[] = {Rig.Find(TEXT("hair_back_06")), Rig.Find(TEXT("hair_outl_06")),
	                      Rig.Find(TEXT("hair_outr_06"))};
	const int32 Chest = Rig.Find(TEXT("spine_05"));
	const FQuat Face = MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
	FMurimHeroHair Hair;
	Hair.Init(Rig);
	TArray<FVector> Before;
	TArray<FVector> Out;
	double Sec = 0.0;
	for (int32 Frame = -1; Out.Num() < Samples * 3; ++Frame)
	{
		const double Dt = Frame < 0 ? 0.0 : FrameSec[Frame % FrameSec.Num()];
		const double Earlier = Sec;
		Sec += Dt;
		TArray<FTransform> Local = Rig.RefLocal; // Leans, twists and nods, each to its own beat
		const FQuat Lean(Face.GetRightVector(), FMath::DegreesToRadians(-14.0 + 14.0 * FMath::Cos(Sec * 5.0)));
		const FQuat Twist(FVector::UpVector, FMath::DegreesToRadians(24.0 * FMath::Sin(Sec * 6.3)));
		const FQuat Rest = Rig.RefComponent[Rig.Pelvis].GetRotation();
		Local[Rig.Pelvis].SetRotation(Local[Rig.Pelvis].GetRotation() * (Rest.Inverse() * Lean * Twist * Rest));
		TArray<FTransform> Component;
		Rig.ToComponent(Local, Component);
		FMurimHeroHairInput Input;
		Input.Dt = Dt;
		Input.ComponentToWorld =
		    FTransform(MurimHeroMath::YawQuat(50.0 * FMath::Sin(Sec * 3.1)),
		               FVector(300.0 * Sec + 60.0 * FMath::Sin(Sec * 4.0), 40.0 * FMath::Cos(Sec * 2.3), 0.0));
		Hair.Step(Rig, Input, Local, Component);
		TArray<FVector> Now;
		for (const int32 Tip : Tips)
		{
			Now.Add(Component[Chest].InverseTransformPosition(Component[Tip].GetLocation()));
		}
		for (double At = (Out.Num() / 3 + 1) * SampleSec; Frame >= 0 && At <= Sec + 1.0e-9 && Out.Num() < Samples * 3;
		     At += SampleSec)
		{
			for (int32 Index = 0; Index < 3; ++Index)
			{
				Out.Add(FMath::Lerp(Before[Index], Now[Index], (At - Earlier) / Dt));
			}
		}
		Before = Now;
	}
	return Out;
}
} // namespace

/** T-ENG-50: a fast or uneven frame rate shows the same hair. Frames too short for a step of their own lose nothing. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimHairRateTest, "Murim.Runtime.HeroAnim.HairAtAnyRate",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimHairRateTest::RunTest(const FString&)
{
	constexpr double SampleSec = 0.05;
	constexpr int32 Samples = 100;
	const TArray<FVector> Expected = TipsThroughMove({1.0 / 120.0}, SampleSec, Samples);
	double Travel = 0.0;
	for (int32 Index = 3; Index < Expected.Num(); ++Index)
	{
		Travel = FMath::Max(Travel, FVector::Dist(Expected[Index], Expected[Index % 3]));
	}
	TestTrue(TEXT("The script really moves her hair"), Travel > 5.0);
	struct FRate
	{
		const TCHAR* Key;
		TArray<double> FrameSec;
	};
	const FRate Rates[] = {{TEXT("30 fps"), {1.0 / 30.0}},
	                       {TEXT("60 fps"), {1.0 / 60.0}},
	                       {TEXT("144 fps"), {1.0 / 144.0}},
	                       {TEXT("165 fps"), {1.0 / 165.0}},
	                       {TEXT("240 fps"), {1.0 / 240.0}},
	                       {TEXT("5, 9 and 7 ms in turn"), {0.005, 0.009, 0.007}},
	                       {TEXT("3 and 21 ms in turn"), {0.003, 0.021}}};
	for (const FRate& Rate : Rates)
	{
		const TArray<FVector> Tips = TipsThroughMove(Rate.FrameSec, SampleSec, Samples);
		double Worst = 0.0;
		double Sum = 0.0;
		for (int32 Index = 0; Index < Expected.Num(); ++Index)
		{
			const double Off = FVector::Dist(Tips[Index], Expected[Index]);
			Worst = FMath::Max(Worst, Off);
			Sum += Off;
		}
		const FString Line =
		    FString::Printf(TEXT("%s: tips %.2f cm from where 120 fps has them at worst, %.2f cm on average, "
		                         "over a swing of %.1f cm"),
		                    Rate.Key, Worst, Sum / Expected.Num(), Travel);
		AddInfo(Line);
		UE_LOG(LogMurimGame, Display, TEXT("HairAtAnyRate %s"), *Line); // A passing test may keep its notes to itself
		TestTrue(FString(Rate.Key) + TEXT(": the hair hangs where it does at 120 fps"),
		         Sum / Expected.Num() < 0.2 && Worst < 0.5);
	}
	return true;
}

/** T-ENG-51: missing or broken data leaves the reference pose, never a crash. */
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

	// Direct MurimHeroAnimCore edge case: unusable rig skips foot solving cleanly.
	{
		FMurimHeroRig EmptyRig;
		FMurimHeroAnimCore UnusableCore;
		UnusableCore.Prepare(EmptyRig, [](EMurimHeroClip, double, TArray<FTransform>&) {});
		FCodeFloor FlatFloor;
		FMurimHeroFrame Frame;
		Frame.Dt = 1.0 / 60.0;
		Frame.Motion.SpeedCmPerSec = 140.0;
		UnusableCore.Update(Frame, FlatFloor);
		TestFalse(TEXT("Unusable rig leaves bUseFeet false"), UnusableCore.GetInput().bUseFeet);
		TestFalse(TEXT("Unusable rig ReportFoot left stays unheld"), UnusableCore.ReportFoot(0).bHeld);
	}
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

	// Direct MurimHeroAnimCore edge-case checks: ReportFoot before Evaluate, FindFloor miss -> NaN,
	// Update pause vs snap, Dt > 0.1 and negative Dt clamps, and Stop with PhaseAlpha <= 0.01.
	{
		FMurimHeroAnimCore DirectCore;
		const IHeroKit& Kit = HeroKit();
		DirectCore.Prepare(Kit.GetRig(), [](EMurimHeroClip, double, TArray<FTransform>&) {});
		DirectCore.Clips = DefaultMeasuredClips();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroFootReport BeforeEval = DirectCore.ReportFoot(Side);
			TestFalse(TEXT("ReportFoot before Evaluate is not score-planted"), BeforeEval.bScorePlanted);
			TestFalse(TEXT("ReportFoot before Evaluate is not held"), BeforeEval.bHeld);
			TestFalse(TEXT("ReportFoot before Evaluate is not out of reach"), BeforeEval.bOutOfReach);
		}
		FCodeFloor MissingFloor;
		MissingFloor.bNothing = true;
		FMurimHeroFootReport MissedFoot = DirectCore.ReportFoot(0);
		FMurimHeroAnimCore::FindFloor(MissingFloor, MissedFoot);
		TestTrue(TEXT("FindFloor miss sets FloorZCm to NaN"), FMath::IsNaN(MissedFoot.FloorZCm));

		FCodeFloor FlatFloor;
		FMurimHeroFootReport HitFoot = DirectCore.ReportFoot(0);
		FMurimHeroAnimCore::FindFloor(FlatFloor, HitFoot);
		TestFalse(TEXT("FindFloor hit returns finite FloorZCm"), FMath::IsNaN(HitFoot.FloorZCm));

		FMurimHeroFrame DirectFrame;
		DirectFrame.Dt = 0.5; // Exceeds 0.1 s clamp
		DirectFrame.Motion.SpeedCmPerSec = 140.0;
		DirectFrame.Motion.bGrounded = true;
		DirectCore.Update(DirectFrame, FlatFloor);
		TestEqual(TEXT("Dt > 0.1 clamps to 0.1 s"), DirectCore.GetInput().Dt, 0.1, 1.0e-6);
		TestEqual(TEXT("First update records speed"), DirectCore.GetInput().SpeedCmPerSec, 140.0, 1.0e-6);

		// Pause (Dt <= 0, bSnap == false) returns early without overwriting speed.
		DirectFrame.Dt = 0.0;
		DirectFrame.bSnap = false;
		DirectFrame.Motion.SpeedCmPerSec = 420.0;
		DirectCore.Update(DirectFrame, FlatFloor);
		TestEqual(TEXT("Zero Dt remains 0.0"), DirectCore.GetInput().Dt, 0.0, 1.0e-6);
		TestEqual(TEXT("Paused update preserves prior speed"), DirectCore.GetInput().SpeedCmPerSec, 140.0, 1.0e-6);

		DirectFrame.Dt = -0.05;
		DirectFrame.bSnap = false;
		DirectCore.Update(DirectFrame, FlatFloor);
		TestEqual(TEXT("Negative Dt clamps to 0.0"), DirectCore.GetInput().Dt, 0.0, 1.0e-6);
		TestEqual(TEXT("Negative Dt pause preserves prior speed"), DirectCore.GetInput().SpeedCmPerSec, 140.0, 1.0e-6);

		// Explicit snap with Dt == 0 bypasses pause early return and resets state.
		DirectFrame.Dt = 0.0;
		DirectFrame.bSnap = true;
		DirectCore.Update(DirectFrame, FlatFloor);
		TestTrue(TEXT("Snap with Dt == 0 propagates bSnap"), DirectCore.GetInput().bSnap);
		TestEqual(TEXT("Snap with Dt == 0 updates speed"), DirectCore.GetInput().SpeedCmPerSec, 420.0, 1.0e-6);

		// Stop phase with PhaseAlpha <= 0.01 (fallback StopLeftSec = 0.2) and PhaseAlpha > 0.01.
		for (const double Alpha : {0.0, 0.005, 0.5})
		{
			FMurimHeroFrame StopFrame;
			StopFrame.Dt = Dt;
			StopFrame.Motion.bGrounded = true;
			StopFrame.Motion.Phase = EMurimHeroPhase::Stop;
			StopFrame.Motion.PhaseTimeSec = 0.1;
			StopFrame.Motion.PhaseAlpha = Alpha;
			StopFrame.Motion.SpeedCmPerSec = 120.0 * (1.0 - Alpha);
			DirectCore.Update(StopFrame, FlatFloor);
			DirectCore.Evaluate([&Kit](EMurimHeroClip Clip, double At, TArray<FTransform>& Out)
			                    { Kit.Sample(Clip, At, Out); });
			TestTrue(TEXT("Stop phase pose stays valid"), DirectCore.GetResult().bValid);
			for (const FTransform& Bone : DirectCore.GetPoser().GetLocal())
			{
				TestFalse(TEXT("Stop phase bone transform stays finite"), Bone.ContainsNaN());
			}
		}
	}
	return true;
}

namespace
{
constexpr double GMostTuckedDeg = 1.6;   // The inside arm toward the ribs. The armlet has no more room than that
constexpr double GMostLeanJumpDeg = 9.0; // Of the trunk in a thirtieth of a second. A whole lean may take four frames

/** The same run drawn twice, with the lean and without it. What is between the two is all that the lean does. */
class FLeanBench
{
public:
	FLeanBench()
	{
		Plain.Init(Bench.Rig);
	}

	void Step(double Dt)
	{
		Bench.Step(Dt);
		Before = Now;
		FMurimHeroPoseInput Input = Bench.Core.GetInput();
		Now = Input.Lean;
		Input.Lean = FMurimHeroLeanNow{};
		Plain.Evaluate(Bench.Core.Clips, Input, [this](EMurimHeroClip Clip, double At, TArray<FTransform>& Out)
		               { Bench.Kit.Sample(Clip, At, Out); });
		WorstJumpDeg = FMath::Max(WorstJumpDeg, FMath::Max(FMath::Abs(Now.SideDeg - Before.SideDeg),
		                                                   FMath::Abs(Now.ForwardDeg - Before.ForwardDeg)) /
		                                            FMath::Max(1.0, 30.0 * Dt));
		for (int32 Side = 0; Side < 2; ++Side)
		{
			LeastOpenDeg = FMath::Min(LeastOpenDeg, OpenDeg(Side));
			MostHipsCm = FMath::Max(MostHipsCm, FMath::Abs(OffCm(Bench.Rig.Pelvis).Z));
		}
		MostHeadCm = FMath::Max(MostHeadCm, FMath::Abs(OffCm(Bench.Rig.Head).Z));
		MostHeadDeg = FMath::Max(MostHeadDeg, Between(Bench.Rig.Head).Size());
	}

	void Run(double Seconds, double Dt)
	{
		for (int32 Frame = 0; Frame < FMath::RoundToInt32(Seconds / Dt); ++Frame)
		{
			Step(Dt);
		}
	}

	/** How a bone is turned beyond the plain pose: x to her right, y forward, in degrees. */
	FVector Between(int32 Bone) const
	{
		const FQuat Off = Leaned()[Bone].GetRotation() * Plain.GetComponent()[Bone].GetRotation().Inverse();
		FVector Turn = Off.GetShortestArcWith(FQuat::Identity).ToRotationVector();
		Turn = Face().UnrotateVector(Turn);
		return FVector(FMath::RadiansToDegrees(-Turn.X), FMath::RadiansToDegrees(Turn.Y),
		               FMath::RadiansToDegrees(Turn.Z));
	}

	/** Which way a bone is turned in the world against the reference pose, to her right. */
	static double YawDegOf(const FHeroBench& Of, int32 Bone)
	{
		const FQuat Turn = Of.Core.GetInput().ComponentToWorld.GetRotation() *
		                   Of.Core.GetPoser().GetComponent()[Bone].GetRotation() *
		                   Of.Rig.RefComponent[Bone].GetRotation().Inverse();
		return MurimHeroMath::YawOf(Turn.RotateVector(MurimHeroMath::YawQuat(Of.Rig.ForwardYawDeg).GetForwardVector()));
	}
	/** How far to the side the locks hang from the head, on average over their tips. */
	double HairAsideCm() const
	{
		double Sum = 0.0;
		int32 Count = 0;
		for (int32 Bone = 0; Bone < Bench.Rig.Num(); ++Bone)
		{
			if (Bench.bIsHairBone[Bone] && !Bench.Rig.Parents.Contains(Bone))
			{
				Sum += Face().UnrotateVector(Leaned()[Bone].GetLocation() - Leaned()[Bench.Rig.Head].GetLocation()).Y;
				++Count;
			}
		}
		return Count > 0 ? Sum / Count : 0.0;
	}

	FVector OffCm(int32 Bone) const
	{
		return Leaned()[Bone].GetLocation() - Plain.GetComponent()[Bone].GetLocation();
	}

	/** How far an upper arm has moved off the ribs, seen from the ribs. Negative toward them. */
	double OpenDeg(int32 Side) const
	{
		return FMath::RadiansToDegrees(FMath::Asin(OutwardOf(Leaned(), Side)) -
		                               FMath::Asin(OutwardOf(Plain.GetComponent(), Side)));
	}

	/** How far an elbow has moved back, seen from the ribs. */
	double BackCm(int32 Side) const
	{
		return Elbow(Plain.GetComponent(), Side).X - Elbow(Leaned(), Side).X;
	}

	bool HasNone() const
	{
		return Now.IsNone();
	}

	FHeroBench Bench;
	FMurimHeroPoser Plain;
	FMurimHeroLeanNow Now;
	FMurimHeroLeanNow Before;
	double WorstJumpDeg = 0.0;
	double LeastOpenDeg = 0.0;
	double MostHipsCm = 0.0;
	double MostHeadCm = 0.0;
	double MostHeadDeg = 0.0;

private:
	const TArray<FTransform>& Leaned() const
	{
		return Bench.Core.GetPoser().GetComponent();
	}
	FQuat Face() const
	{
		const FMurimHeroPoseInput& Input = Bench.Core.GetInput();
		return MurimHeroMath::YawQuat(Input.FacingYawDeg) * Input.ComponentToWorld.GetRotation().Inverse();
	}
	/** An elbow from its shoulder, in the frame of the ribs. Forward, right, up. */
	FVector Elbow(const TArray<FTransform>& Pose, int32 Side) const
	{
		const FMurimHeroRig& Rig = Bench.Rig;
		const FQuat Ribs = Pose[Rig.Chest].GetRotation() * Rig.RefComponent[Rig.Chest].GetRotation().Inverse() *
		                   MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
		return Ribs.UnrotateVector(Pose[Rig.LowerArms[Side]].GetLocation() - Pose[Rig.UpperArms[Side]].GetLocation());
	}
	double OutwardOf(const TArray<FTransform>& Pose, int32 Side) const
	{
		return FMath::Clamp(Elbow(Pose, Side).GetSafeNormal().Y * (Side == 0 ? -1.0 : 1.0), -1.0, 1.0);
	}
};

struct FLeanRun
{
	double PeakDeg = 0.0;
	double PeakSec = 0.0;
	double OpenDeg = 0.0; // The outside arm at its most
	double GoneSec = UE_BIG_NUMBER;
	double LeastOutsideDeg = 0.0;
	double LooksDeg = 0.0; // The head beyond the chest, into the corner
	double ChestSec = 0.0; // When the chest has half its way round, and the head
	double HeadSec = 0.0;
	double HairCm = 0.0; // The locks off the way they hang on the straight, to the side
	double HairSec = 0.0;
	double HipsDeg = 0.0;
	TArray<double> At30; // The lean at every thirtieth of a second
};

/** One corner out of a straight run, from the frame the player asks for it. */
FLeanRun WatchCorner(FAutomationTestBase& Test, const FGaitRow& Gait, double TurnDeg, double RunSec, double Dt)
{
	const FString What =
	    FString::Printf(TEXT("%s corner %.0f after %.2f s at %.0f fps"), Gait.Name, TurnDeg, RunSec, 1.0 / Dt);
	FLeanBench Lean;
	Lean.Bench.Go(0.0, Gait.bSprint, Gait.bWalk);
	Lean.Run(RunSec, Dt);
	Test.TestTrue(What + TEXT(": nothing is added on the straight"), Lean.HasNone());
	Lean.Bench.ClearLog();
	Lean.Bench.Go(TurnDeg, Gait.bSprint, Gait.bWalk);
	FLeanRun Run;
	const double Way = FMath::Sign(TurnDeg);
	const int32 Outside = Way > 0.0 ? 0 : 1;
	const int32 EveryFrames = FMath::RoundToInt32(1.0 / (30.0 * Dt));
	double TurnedSec = 0.0;
	double StepsPerSec = 3.0;
	double LeastDeg = 0.0;
	const double HairBefore = Lean.HairAsideCm();
	// The clips twist her chest with every stride. Her twin runs straight on and shows how much of it is theirs.
	FHeroBench Twin;
	Twin.Go(0.0, Gait.bSprint, Gait.bWalk);
	Twin.Run(RunSec, Dt);
	for (int32 Frame = 1; Frame <= FMath::RoundToInt32(1.6 / Dt); ++Frame)
	{
		Lean.Step(Dt);
		Twin.Step(Dt);
		const double ChestYaw =
		    (FLeanBench::YawDegOf(Lean.Bench, Twin.Rig.Chest) - FLeanBench::YawDegOf(Twin, Twin.Rig.Chest)) * Way;
		const double HeadYaw =
		    (FLeanBench::YawDegOf(Lean.Bench, Twin.Rig.Head) - FLeanBench::YawDegOf(Twin, Twin.Rig.Head)) * Way;
		Run.ChestSec = Run.ChestSec == 0.0 && ChestYaw > 45.0 ? Frame * Dt : Run.ChestSec;
		Run.HeadSec = Run.HeadSec == 0.0 && HeadYaw > 45.0 ? Frame * Dt : Run.HeadSec;
		Run.LooksDeg = FMath::Max(Run.LooksDeg, HeadYaw - ChestYaw);
		const double Hair = FMath::Abs(Lean.HairAsideCm() - HairBefore);
		Run.HairSec = Hair > Run.HairCm ? Frame * Dt : Run.HairSec;
		Run.HairCm = FMath::Max(Run.HairCm, Hair);
		Run.LeastOutsideDeg = FMath::Min(Run.LeastOutsideDeg, Lean.OpenDeg(Outside));
		const double Sec = Frame * Dt;
		const double Deg = Lean.Now.SideDeg * Way;
		const FMurimHeroMotion& Motion = Lean.Bench.Model.GetMotion();
		TurnedSec = FMath::Abs(FRotator::NormalizeAxis(Motion.FacingYawDeg - TurnDeg)) > 0.5 ? Sec : TurnedSec;
		StepsPerSec = Motion.StepsPerSec;
		if (Deg > Run.PeakDeg)
		{
			Run.PeakDeg = Deg;
			Run.PeakSec = Sec;
			Run.HipsDeg = Lean.Between(Lean.Bench.Rig.Pelvis).X * Way;
			const FVector Chest = Lean.Between(Lean.Bench.Rig.Chest);
			Test.TestTrue(What + TEXT(": the drawn chest leans as far as it should"),
			              FMath::IsNearlyEqual(Chest.X * Way, Deg, 0.2));
		}
		LeastDeg = FMath::Min(LeastDeg, Deg);
		Run.OpenDeg = FMath::Max(Run.OpenDeg, Lean.OpenDeg(Outside));
		Run.GoneSec = Lean.HasNone() ? FMath::Min(Run.GoneSec, Sec - TurnedSec) : UE_BIG_NUMBER;
		if (Frame % EveryFrames == 0)
		{
			Run.At30.Add(Lean.Now.SideDeg * Way);
		}
	}
	Test.AddInfo(FString::Printf(
	    TEXT("%s: %.2f degrees in after %.3f s, hips %.2f, outside arm %.1f out, least %.2f, gone %.2f s after the "
	         "turn, hips move %.2f cm, head %.2f cm and %.2f degrees, back past upright %.3f"),
	    *What, Run.PeakDeg, Run.PeakSec, Run.HipsDeg, Run.OpenDeg, Lean.LeastOpenDeg, Run.GoneSec, Lean.MostHipsCm,
	    Lean.MostHeadCm, Lean.MostHeadDeg, LeastDeg));
	Test.AddInfo(
	    FString::Printf(TEXT("%s: half round after %.3f s with the head and %.3f s with the chest, head at most "
	                         "%.1f degrees ahead, locks furthest aside (%.1f cm) after %.3f s, outside arm at "
	                         "least %.2f"),
	                    *What, Run.HeadSec, Run.ChestSec, Run.LooksDeg, Run.HairCm, Run.HairSec, Run.LeastOutsideDeg));
	Test.TestTrue(What + TEXT(": the head is round before the chest"),
	              Run.HeadSec <= Run.ChestSec && Run.LooksDeg > 2.0 && Run.LooksDeg < 25.0);
	Test.TestTrue(What + TEXT(": the outside arm never moves toward the ribs"), Run.LeastOutsideDeg > -0.05);
	Test.TestTrue(What + TEXT(": she never leans out of it"), LeastDeg > -0.05);
	Test.TestTrue(What + TEXT(": back in the plain loop within two strides"), Run.GoneSec <= 4.0 / StepsPerSec);
	Test.TestTrue(What + TEXT(": the lean has no pop"), Lean.WorstJumpDeg < GMostLeanJumpDeg);
	Test.TestTrue(What + TEXT(": no arm goes in toward the ribs"), Lean.LeastOpenDeg > -GMostTuckedDeg);
	Test.TestTrue(What + TEXT(": the outside arm balances her"), Run.OpenDeg > Run.PeakDeg);
	Test.TestTrue(What + TEXT(": the hips keep their height"), Lean.MostHipsCm < 1.0);
	Test.TestTrue(What + TEXT(": the head stays level"), Lean.MostHeadDeg < 1.0 && Lean.MostHeadCm < 1.5);
	CheckContact(Test, Lean.Bench, What, Gait.MinPlanted * 0.6);
	return Run;
}

/** Right-angle corners at a jog and a sprint, both ways and at two places in the stride. */
void CheckLeanInCorners(FAutomationTestBase& Test)
{
	double Peak[2] = {};
	for (int32 Fast = 0; Fast < 2; ++Fast)
	{
		const FGaitRow& Gait = GGaits[1 + Fast];
		for (const double RunSec : {2.0, 2.0 + 1.0 / Gait.StepsPerSec})
		{
			TArray<double> First;
			for (const double Dt : GTimeSteps)
			{
				const FLeanRun Right = WatchCorner(Test, Gait, 90.0, RunSec, Dt);
				const FLeanRun Left = WatchCorner(Test, Gait, -90.0, RunSec, Dt);
				const FString What = FString::Printf(TEXT("%s at %.0f fps"), Gait.Name, 1.0 / Dt);
				Test.TestTrue(What + TEXT(": as far to the left as to the right"),
				              FMath::IsNearlyEqual(Left.PeakDeg, Right.PeakDeg, 0.01));
				Test.TestTrue(What + TEXT(": a few degrees"),
				              Right.PeakDeg > (Fast ? 6.0 : 3.5) && Right.PeakDeg < (Fast ? 8.5 : 6.0));
				Test.TestTrue(What + TEXT(": the hips have a share"),
				              FMath::IsNearlyEqual(Right.HipsDeg, Right.PeakDeg * FMurimHeroRig::HipsLeanShare, 0.2));
				Peak[Fast] = Right.PeakDeg;
				First = First.IsEmpty() ? Right.At30 : First;
				double Apart = 0.0;
				for (int32 Index = 0; Index < FMath::Min(First.Num(), Right.At30.Num()); ++Index)
				{
					Apart = FMath::Max(Apart, FMath::Abs(First[Index] - Right.At30[Index]));
				}
				Test.AddInfo(FString::Printf(TEXT("%s: at most %.2f degrees from 30 fps"), *What, Apart));
				Test.TestTrue(What + TEXT(": the same lean at any frame rate"), Apart < 1.0);
			}
		}
	}
	Test.TestTrue(TEXT("She leans further at a sprint than at a jog"), Peak[1] > Peak[0] + 1.0);
	FLeanBench Walk;
	Walk.Bench.Go(0.0, false, true);
	Walk.Run(1.5, 1.0 / 60.0);
	Walk.Bench.Go(90.0, false, true);
	double Most = 0.0;
	for (int32 Frame = 0; Frame < 60; ++Frame)
	{
		Walk.Step(1.0 / 60.0);
		Most = FMath::Max(Most, FMath::Abs(Walk.Now.SideDeg));
	}
	Test.TestTrue(TEXT("At a walk she turns upright"), Most < 1.0e-6);
}

/** The key for the sprint and letting go of it: from the first frame, one way only, and over within two strides. */
void CheckLeanWithPace(FAutomationTestBase& Test)
{
	for (const double Dt : GTimeSteps)
	{
		for (const bool bFaster : {true, false})
		{
			const FString What = FString::Printf(TEXT("%s at %.0f fps"),
			                                     bFaster ? TEXT("Jog to sprint") : TEXT("Sprint to jog"), 1.0 / Dt);
			const double Way = bFaster ? 1.0 : -1.0;
			FLeanBench Lean;
			Lean.Bench.Go(0.0, !bFaster, false);
			Lean.Run(2.0, Dt);
			Test.TestTrue(What + TEXT(": nothing is added at an even pace"), Lean.HasNone());
			Lean.Bench.ClearLog();
			Lean.Bench.Go(0.0, bFaster, false);
			double Peak = 0.0;
			double PeakSec = 0.0;
			double Least = 0.0;
			double Back = 0.0;
			double GoneSec = UE_BIG_NUMBER;
			for (int32 Frame = 1; Frame <= FMath::RoundToInt32(1.5 / Dt); ++Frame)
			{
				Lean.Step(Dt);
				const double Deg = Lean.Now.ForwardDeg * Way;
				if (Frame == 1)
				{
					Test.AddInfo(FString::Printf(TEXT("%s: %.2f degrees in the first frame"), *What, Deg));
					Test.TestTrue(What + TEXT(": it begins in the first frame"), Deg > 0.05);
				}
				PeakSec = Deg > Peak ? Frame * Dt : PeakSec;
				Peak = FMath::Max(Peak, Deg);
				Least = FMath::Min(Least, Deg);
				Back = FMath::Max(Back, FMath::Max(Lean.BackCm(0), Lean.BackCm(1)));
				GoneSec = Lean.HasNone() ? FMath::Min(GoneSec, Frame * Dt) : UE_BIG_NUMBER;
			}
			Test.AddInfo(FString::Printf(TEXT("%s: %.2f degrees after %.3f s, back past upright %.3f, elbow %.1f cm "
			                                  "further back, gone after %.2f s, head %.2f cm, hips %.2f cm"),
			                             *What, Peak, PeakSec, Least, Back, GoneSec, Lean.MostHeadCm, Lean.MostHipsCm));
			Test.TestTrue(What + TEXT(": a few degrees"), Peak > (bFaster ? 2.5 : 1.2) && Peak < 6.0);
			Test.TestTrue(What + TEXT(": there is no wind-up"), Least > -0.05);
			Test.TestTrue(What + TEXT(": over within two strides"), GoneSec < 4.0 / GGaits[1].StepsPerSec);
			Test.TestTrue(What + TEXT(": the elbow drives back only as she pushes off"),
			              bFaster ? Back > 1.0 : Back < 0.5);
			Test.TestTrue(What + TEXT(": no pop"), Lean.WorstJumpDeg < GMostLeanJumpDeg);
			CheckContact(Test, Lean.Bench, What, 0.08);
		}
	}
}

/** Out of a sharp corner at a run she leans forward for about 0.35 s more. A bend or a walk adds nothing. */
void CheckLeanOutOfCorner(FAutomationTestBase& Test)
{
	struct FTurnRow
	{
		const FGaitRow& Gait;
		double TurnDeg;
		double MostDeg;
	};
	for (const FTurnRow& Row : {FTurnRow{GGaits[1], 90.0, 6.5}, FTurnRow{GGaits[2], -90.0, 3.5},
	                            FTurnRow{GGaits[2], 45.0, 0.0}, FTurnRow{GGaits[0], 90.0, 0.0}})
	{
		for (const double Dt : GTimeSteps)
		{
			FLeanBench Lean;
			Lean.Bench.Go(0.0, Row.Gait.bSprint, Row.Gait.bWalk);
			Lean.Run(2.0, Dt);
			Lean.Bench.Go(Row.TurnDeg, Row.Gait.bSprint, Row.Gait.bWalk);
			double Peak = 0.0;
			double Least = 0.0;
			double HalfSec = 0.0; // For how long it is more than half there
			for (int32 Frame = 1; Frame <= FMath::RoundToInt32(1.0 / Dt); ++Frame)
			{
				Lean.Step(Dt);
				Peak = FMath::Max(Peak, Lean.Now.ForwardDeg);
				Least = FMath::Min(Least, Lean.Now.ForwardDeg);
				HalfSec += Lean.Now.ForwardDeg > 0.5 * Row.MostDeg ? Dt : 0.0;
			}
			const FString What =
			    FString::Printf(TEXT("%s, %.0f degrees round at %.0f fps: %.2f degrees forward, %.2f s"), Row.Gait.Name,
			                    Row.TurnDeg, 1.0 / Dt, Peak, HalfSec);
			Test.AddInfo(What);
			Test.TestTrue(What, Row.MostDeg > 0.0
			                        ? FMath::IsNearlyEqual(Peak, Row.MostDeg, 0.5) && HalfSec > 0.25 && HalfSec < 0.45
			                        : FMath::Abs(Peak) < 1.0e-6);
			Test.TestTrue(What + TEXT(", never back"), Least > -0.05);
			Test.TestTrue(What + TEXT(", over within a second"), FMath::Abs(Lean.Now.ForwardDeg) < 0.05);
			Test.TestTrue(What + TEXT(", no pop"), Lean.WorstJumpDeg < GMostLeanJumpDeg);
		}
	}
}

/** Whatever the player does next, the lean goes over into it. */
void CheckLeanInterrupted(FAutomationTestBase& Test)
{
	struct FLeanMove
	{
		double Sec;
		double YawDeg;
		bool bSprint;
		bool bGoes = true;
	};
	struct FLeanScript
	{
		const TCHAR* Name;
		TArray<FLeanMove> Moves;
	};
	const FLeanScript Scripts[] = {
	    {TEXT("Turned back in mid turn"),
	     {{0.1, 90.0, false}, {0.1, -20.0, false}, {0.15, 70.0, false}, {1.0, 0.0, false}}},
	    {TEXT("Zigzag at a sprint"), {{0.2, 60.0, true}, {0.2, -60.0, true}, {0.2, 60.0, true}, {1.0, 0.0, true}}},
	    {TEXT("Reversed out of a corner"), {{0.12, 90.0, true}, {0.9, -90.0, true}, {1.0, 0.0, true}}},
	    {TEXT("Stopped in a corner"), {{0.12, 90.0, false}, {0.1, 90.0, false, false}, {1.0, 90.0, false}}},
	    {TEXT("Sprint tapped"), {{0.07, 0.0, true}, {0.07, 0.0, false}, {0.1, 0.0, true}, {1.2, 0.0, false}}},
	    {TEXT("Pressed into a corner"), {{0.05, 45.0, true}, {0.1, 90.0, false}, {1.2, 90.0, true}}},
	};
	for (const FLeanScript& Script : Scripts)
	{
		for (const double Dt : GTimeSteps)
		{
			const FString What = FString::Printf(TEXT("%s at %.0f fps"), Script.Name, 1.0 / Dt);
			FLeanBench Lean;
			Lean.Bench.Go(0.0, Script.Moves[0].bSprint, false);
			Lean.Run(1.5, Dt);
			Lean.Bench.ClearLog();
			for (const FLeanMove& Move : Script.Moves)
			{
				Lean.Bench.Go(Move.YawDeg, Move.bSprint, false);
				if (!Move.bGoes)
				{
					Lean.Bench.Halt();
				}
				Lean.Run(Move.Sec, Dt);
			}
			Test.AddInfo(FString::Printf(TEXT("%s: the lean moves %.2f degrees in a frame, arms %.2f in"), *What,
			                             Lean.WorstJumpDeg, -Lean.LeastOpenDeg));
			Lean.Run(4.0 / GGaits[1].StepsPerSec, Dt);
			Test.TestTrue(What + TEXT(": nothing is left of it"), Lean.HasNone());
			Test.TestTrue(What + TEXT(": the lean has no pop"), Lean.WorstJumpDeg < GMostLeanJumpDeg);
			Test.TestTrue(What + TEXT(": no arm goes in toward the ribs"), Lean.LeastOpenDeg > -GMostTuckedDeg);
			CheckContact(Test, Lean.Bench, What, 0.08);
		}
	}
}

/** Put somewhere else in the middle of a turn, she stands there as if she had never moved. */
void CheckTeleportFromTurn(FAutomationTestBase& Test)
{
	constexpr double Dt = 1.0 / 60.0;
	for (const FGaitRow& Gait : GGaits)
	{
		FHeroBench Moved;
		Moved.Go(0.0, Gait.bSprint, Gait.bWalk);
		Moved.Run(1.5, Dt);
		Moved.Go(120.0, Gait.bSprint, Gait.bWalk);
		Moved.Run(0.1, Dt);
		Moved.Root += FVector(5000.0, -3000.0, 0.0);
		FHeroBench Fresh;
		double Most = 0.0;
		for (FHeroBench* Bench : {&Moved, &Fresh})
		{
			Bench->Halt();
			Bench->Model.Reset(130.0);
			Bench->Pose(Bench->Model.GetMotion(), Dt);
		}
		for (int32 Frame = 0; Frame < 20; ++Frame)
		{
			Moved.Step(Dt);
			Fresh.Step(Dt);
			for (const int32 Bone : {Moved.Rig.Chest, Moved.Rig.Head})
			{
				const FQuat Now = Moved.Core.GetPoser().GetComponent()[Bone].GetRotation();
				Most = FMath::Max(Most, Now.AngularDistance(Fresh.Core.GetPoser().GetComponent()[Bone].GetRotation()));
			}
		}
		Most = FMath::RadiansToDegrees(Most);
		Test.AddInfo(
		    FString::Printf(TEXT("%s, teleported in a turn: chest and head %.3f degrees off"), Gait.Name, Most));
		Test.TestTrue(FString(Gait.Name) + TEXT(": a turn does not outlast a teleport"), Most < 0.01);
	}
}

/** From rest, in the air, on a flight, against a wall and after a teleport nothing may be added. */
void CheckNoLeanElsewhere(FAutomationTestBase& Test)
{
	constexpr double Dt = 1.0 / 60.0;
	{
		FLeanBench Lean;
		Lean.Bench.Go(0.0, true, false);
		double Most = 0.0;
		for (int32 Frame = 0; Frame < 16; ++Frame) // The code kit has no start clip and its loop follows after a moment
		{
			Lean.Step(Dt);
			Most = FMath::Max(Most, FMath::Abs(Lean.Now.SideDeg));
		}
		Test.TestTrue(TEXT("A straight start leans to neither side"), Most < 1.0e-6);
		Lean.Run(2.0, Dt);
		Lean.Bench.Go(90.0, true, false);
		Lean.Run(0.15, Dt);
		Test.TestTrue(TEXT("She leans into the corner"), Lean.Now.SideDeg > 3.0);
		Lean.Bench.Intent.bJumpPressed = true;
		Lean.Run(0.3, Dt);
		Test.TestTrue(TEXT("In the air the lean goes"),
		              !Lean.Bench.Model.GetMotion().bGrounded && FMath::Abs(Lean.Now.SideDeg) < 0.3);
		Lean.Run(1.5, Dt);
		Lean.Bench.Go(0.0, true, false);
		Lean.Run(0.15, Dt);
		Test.TestTrue(TEXT("She leans into the next corner"), Lean.Now.SideDeg < -3.0);
		Lean.Bench.Root += FVector(5000.0, -3000.0, 0.0);
		Lean.Bench.Halt();
		Lean.Bench.Model.Reset(130.0);
		Lean.Step(Dt);
		Test.TestTrue(TEXT("Nothing of it survives a teleport"), Lean.HasNone());
	}
	{
		FLeanBench Lean;
		Lean.Bench.Go(0.0, false, false);
		Lean.Run(1.5, Dt);
		Lean.Bench.Go(0.0, true, false);
		Lean.Bench.MostCmPerSec = 250.0;
		Lean.Run(1.0, Dt);
		Test.TestTrue(TEXT("The push against a wall ends"), FMath::Abs(Lean.Now.ForwardDeg) < 1.0e-6);
	}
	{
		FLeanBench Lean;
		Lean.Bench.Floor.TreadCm = 29.5;
		Lean.Bench.Floor.RiseCm = 17.9;
		Lean.Bench.Floor.LengthCm = 29.5 * 60.0;
		Lean.Bench.Root.X = -800.0;
		Lean.Bench.Go(0.0, true, false);
		double Most = 0.0;
		int32 On = 0;
		for (int32 Frame = 0; Frame < 200; ++Frame)
		{
			Lean.Step(Dt);
			On = Lean.Bench.Model.GetMotion().bStairs ? On + 1 : 0;
			Most = On > 20 ? FMath::Max(Most, FMath::Abs(Lean.Now.ForwardDeg) + FMath::Abs(Lean.Now.SideDeg)) : Most;
		}
		Test.TestTrue(TEXT("On a flight nothing is added"), On > 30 && Most < 0.05);
	}
}
} // namespace

/** What no clip can hold: her trunk goes into a corner and into a change of pace, and comes back out of it. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimLeanCornerTest, "Murim.Runtime.HeroAnim.LeansIntoCorners",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimLeanCornerTest::RunTest(const FString&)
{
	CheckLeanInCorners(*this);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroAnimLeanPaceTest, "Murim.Runtime.HeroAnim.LeansWithPace",
                                 GMurimHeroAnimTestFlags)
bool FMurimHeroAnimLeanPaceTest::RunTest(const FString&)
{
	CheckLeanWithPace(*this);
	CheckLeanOutOfCorner(*this);
	CheckLeanInterrupted(*this);
	CheckNoLeanElsewhere(*this);
	CheckTeleportFromTurn(*this);
	return true;
}

namespace
{
// --- The public flight as it stands in the city ---------------------------------------------------------------------

constexpr double GFlightX = -4600.0; // She runs up the middle of it, along +Y
constexpr double GFlightFootY = 15600.0;
constexpr double GFlightTopY = 17610.0;
constexpr double GFlightTreadCm = 28.8;
constexpr double GFlightRiseCm = 16.4;
constexpr double GTestStillCmPerSec = 40.0;

struct FFlightRun
{
	const FGaitRow* Gait = nullptr;
	bool bUp = true;
	double StartCm = 0.0; // Further back than the usual place
	double Dt = 1.0 / 60.0;
	double FromCm = 0.0; // Above zero: sets off this near the first riser instead
	EOnFlight Then = EOnFlight::GoesOn;
	double AfterCm = 0.0; // Since she set off
	double MostSec = 40.0;
};

/** Where the first riser is on her way, looked up in the stone itself. */
double FirstRiserY(const IMurimHeroFloor& Floor, double Way)
{
	double Y = Way > 0.0 ? GFlightFootY - 20.0 : GFlightTopY;
	double Z = Way > 0.0 ? 1200.0 : 2001.0;
	double Before = Z;
	for (int32 Step = 0; Step < 100; ++Step, Y += 4.0 * Way)
	{
		FVector Top;
		FVector Ignored;
		Z = Floor.FindTop(FVector(GFlightX, Y, Z), 40.0, 40.0, Top, Ignored) ? Top.Z : Z;
		if (Step > 0 && FMath::Abs(Z - Before) > 0.6 * GFlightRiseCm)
		{
			break;
		}
		Before = Z;
	}
	return Y;
}

/** The height her body goes at over uneven steps: the mean of one tread. */
double LineOver(const IMurimHeroFloor& Floor, const FVector& Root)
{
	double Sum = 0.0;
	int32 Found = 0;
	for (int32 Index = -7; Index <= 7; ++Index)
	{
		FVector Top;
		FVector Ignored;
		if (Floor.FindTop(Root + FVector(0.0, Index * GFlightTreadCm / 14.0, 0.0), 45.0, 45.0, Top, Ignored))
		{
			Sum += Top.Z;
			++Found;
		}
	}
	return Found > 0 ? Sum / Found : Root.Z;
}

/** One sole against the stone, looked up on a grid of its own and not through the solver's reading. */
struct FSoleLog
{
	double KneeJumpDeg = 0.0; // On the finished leg, including the frames when the foot is in the air
	double InCm = 0.0;        // A held sole in the stone under its ball
	double OverCm = 0.0;      // A held sole over the highest stone from heel to toe
	double BounceCm = 0.0;    // Up and down again between landing and lift-off
	double OffSec = 0.0;      // In the air without a break while she stands
	double SlipCm = 0.0;
	int32 Contacts = 0;
	int32 Sunk = 0;
	int32 Bounces = 0;
	FString InWhere = TEXT("nowhere");
	FString OverWhere = TEXT("nowhere");
	FString BounceWhere = TEXT("nowhere");
	FString SlipWhere = TEXT("nowhere");
	FFootWay Way;

	void AddKnee(double Deg)
	{
		if (LastKneeDeg >= 0.0)
		{
			KneeJumpDeg = FMath::Max(KneeJumpDeg, FMath::Abs(Deg - LastKneeDeg));
		}
		LastKneeDeg = Deg;
	}

	void Add(const IMurimHeroFloor& Floor, const FMurimHeroFootReport& Foot, const FVector& Along, double Dt,
	         bool bRests)
	{
		Sec += Dt;
		Look(Floor, Foot.SoleCm, Along);
		const FString Here =
		    FString::Printf(TEXT("%.2f s, %.0f %.0f %.0f"), Sec, Foot.SoleCm.X, Foot.SoleCm.Y, Foot.SoleCm.Z);
		if (Foot.bHeld)
		{
			const double In = BallCm - Foot.SoleCm.Z;
			Contacts += bWasHeld ? 0 : 1;
			bWasSunk &= bWasHeld;
			Sunk += In > GInStoneCm && !bWasSunk ? 1 : 0;
			bWasSunk |= In > GInStoneCm;
			InWhere = In > InCm ? Here : InWhere;
			InCm = FMath::Max(InCm, In);
			OverWhere = Foot.SoleCm.Z - HighestCm > OverCm ? Here : OverWhere;
			OverCm = FMath::Max(OverCm, Foot.SoleCm.Z - HighestCm);
		}
		bWasHeld = Foot.bHeld;
		AddBounce(Foot.SoleCm, Dt, bRests, Here);
		UpSec = bRests && Foot.SoleCm.Z - HighestCm > 1.5 ? UpSec + Dt : 0.0;
		OffSec = FMath::Max(OffSec, UpSec);
		Slip.Add(Foot, Sec);
	}
	void End()
	{
		Slip.End();
		SlipCm = Slip.WorstDragCm;
		SlipWhere = Slip.Where;
	}

private:
	void Look(const IMurimHeroFloor& Floor, const FVector& Sole, const FVector& Along)
	{
		const FVector Across(-Along.Y, Along.X, 0.0);
		TArray<double, TInlineAllocator<9>> Ball;
		HighestCm = -UE_BIG_NUMBER;
		for (int32 Forth = -5; Forth <= 2; ++Forth)
		{
			for (int32 Side = -1; Side <= 1; ++Side)
			{
				FVector Top;
				FVector Ignored;
				if (!Floor.FindTop(Sole + Along * (3.0 * Forth) + Across * (3.5 * Side), 30.0, 60.0, Top, Ignored))
				{
					continue;
				}
				HighestCm = FMath::Max(HighestCm, Top.Z);
				if (FMath::Abs(Forth) <= 1)
				{
					Ball.Add(Top.Z);
				}
			}
		}
		Ball.Sort();
		BallCm = Ball.IsEmpty() ? -UE_BIG_NUMBER : Ball[Ball.Num() / 2];
	}
	void AddBounce(const FVector& Sole, double Dt, bool bRests, const FString& Here)
	{
		const bool bStill = FVector::Dist2D(Sole, BeforeCm) < GTestStillCmPerSec * Dt; // It does not just pass
		BeforeCm = Sole;
		if (Sole.Z - HighestCm > 1.0 || !bStill)
		{
			PeakCm = FMath::Max(PeakCm, Sole.Z - LandedCm.Z);
			return;
		}
		const bool bSameSpot = bLanded && FVector::Dist2D(Sole, LandedCm) < 12.0 && Sec - LandedSec < 0.5;
		if (bSameSpot && PeakCm > GStepClearCm && !bRests)
		{
			++Bounces;
			BounceWhere = PeakCm > BounceCm ? Here : BounceWhere;
			BounceCm = FMath::Max(BounceCm, PeakCm);
		}
		bLanded = true;
		LandedCm = Sole;
		LandedSec = Sec;
		PeakCm = 0.0;
	}

	double Sec = 0.0;
	double LastKneeDeg = -1.0;
	double BallCm = 0.0;
	double HighestCm = 0.0;
	double PeakCm = 0.0;
	double UpSec = 0.0;
	FVector BeforeCm = FVector::ZeroVector;
	FVector LandedCm = FVector::ZeroVector;
	double LandedSec = 0.0;
	bool bLanded = false;
	bool bWasHeld = false;
	bool bWasSunk = false;
	FFloorLog Slip;
};

/** Caches 1D height lookups along the static public flight centerline to avoid 45 redundant traces per frame. */
struct FFlightProfileCache
{
	const IMurimHeroFloor* Floor = nullptr;
	TMap<int32, double> HeightsCm;
	double FirstRiserUpY = 0.0;
	double FirstRiserDownY = 0.0;
	bool bHasFirstRisers = false;

	explicit FFlightProfileCache(const IMurimHeroFloor& InFloor) : Floor(&InFloor) {}

	double FirstRiser(double Way)
	{
		if (!bHasFirstRisers)
		{
			FirstRiserUpY = FirstRiserY(*Floor, 1.0);
			FirstRiserDownY = FirstRiserY(*Floor, -1.0);
			bHasFirstRisers = true;
		}
		return Way > 0.0 ? FirstRiserUpY : FirstRiserDownY;
	}

	double LineZ(const FVector& Root)
	{
		const int32 Key = FMath::RoundToInt32(Root.Y);
		if (const double* Found = HeightsCm.Find(Key))
		{
			return *Found;
		}
		const double Z = LineOver(*Floor, FVector(GFlightX, static_cast<double>(Key), Root.Z));
		HeightsCm.Add(Key, Z);
		return Z;
	}

	FMurimHeroGround GroundAt(const FVector& Root, double Way)
	{
		const FVector Ahead(0.0, Way * GFlightTreadCm, 0.0);
		const double Rise = LineZ(Root + Ahead) - LineZ(Root - Ahead);
		FMurimHeroGround Ground;
		Ground.bStairs = FMath::Abs(Rise) > 0.5 * GFlightRiseCm;
		Ground.TreadDepthCm = GFlightTreadCm;
		Ground.RiseCm = FMath::Sign(Rise) * GFlightRiseCm;
		return Ground;
	}
};

/** Over the whole flight and to a stand beyond it. The bench brings the hero, the floor may be numbers or the city. */
template <class TBench, class TReadGround>
bool WalkPublicFlight(TBench& Bench, const IMurimHeroFloor& Floor, FFlightProfileCache& Profile, const FFlightRun& Run,
                      FSoleLog (&Logs)[2], TReadGround ReadGround, bool bMeasure)
{
	const double Way = Run.bUp ? 1.0 : -1.0;
	const double Goal = Run.bUp ? GFlightTopY + 40.0 : GFlightFootY - 20.0;
	Bench.Root = FVector(GFlightX, Run.bUp ? GFlightFootY - Run.StartCm : GFlightTopY + Run.StartCm, 0.0);
	Bench.Root.Y = Run.FromCm > 0.0 ? Profile.FirstRiser(Way) - Way * Run.FromCm : Bench.Root.Y;
	const double FromY = Bench.Root.Y;
	Bench.Root.Z = Run.bUp ? 1200.0 : 2001.0;
	Bench.Root.Z = Profile.LineZ(Bench.Root);
	Bench.Model.Reset(90.0 * Way);
	FMurimHeroIntent Intent;
	double RestSec = 0.0;
	double Sec = 0.0;
	for (; Sec < Run.MostSec && RestSec < 1.0; Sec += Run.Dt)
	{
		const bool bThen = Run.Then != EOnFlight::GoesOn && FMath::Abs(Bench.Root.Y - FromY) > Run.AfterCm;
		const bool bStops = bThen && Run.Then == EOnFlight::Stops;
		const FGaitRow& Gait = bThen && !bStops ? GGaits[(Run.Gait - GGaits + 1) % 3] : *Run.Gait;
		const bool bGoes = Sec > 0.3 && !bStops && (Goal - Bench.Root.Y) * Way > 0.0;
		Intent.MoveDir = FMurimVec2{0.0, bGoes ? Way : 0.0};
		Intent.bSprint = Gait.bSprint;
		Intent.bWalk = Gait.bWalk;
		Bench.Model.Step(Run.Dt, Intent, ReadGround(Bench.Root, Way));
		const FMurimVec2 Moved = AdvanceBody(Bench.Model, Run.Dt, Bench.Root);
		Bench.Root.Z = Profile.LineZ(Bench.Root);
		Bench.Model.CommitResolved(Moved, 0.0, Run.Dt);
		Bench.Pose(Bench.Model.GetMotion(), Run.Dt, bMeasure);
		const bool bRests = Bench.Model.GetMotion().Phase == EMurimHeroPhase::Idle;
		RestSec = bRests && Sec > 1.0 ? RestSec + Run.Dt : 0.0;
		const FVector Along = MurimHeroMath::YawQuat(Bench.Model.GetMotion().FacingYawDeg).GetForwardVector();
		for (int32 Side = 0; Side < 2 && Sec > 0.2; ++Side)
		{
			const FMurimHeroFootReport Foot = Bench.Report(Side);
			Logs[Side].AddKnee(Bench.KneeDeg(Side));
			Logs[Side].Add(Floor, Foot, Along, Run.Dt, bRests);
			Logs[Side].Way.Add(
			    Side, Foot, Bench.Model.GetMotion().SpeedCmPerSec, Run.Dt,
			    FString::Printf(TEXT("%.2f s, %.0f %.0f %.0f"), Sec, Foot.SoleCm.X, Foot.SoleCm.Y, Foot.SoleCm.Z));
		}
	}
	Logs[0].End();
	Logs[1].End();
	return RestSec >= 1.0 || (Run.MostSec < 40.0 && Sec >= Run.MostSec);
}

/** The limits a player sees on uneven steps, at every gait and frame rate. */
void CheckSoles(FAutomationTestBase& Test, const FSoleLog (&Logs)[2], const FString& What)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FSoleLog& Log = Logs[Side];
		const FString Foot = What + (Side == 0 ? TEXT(", left") : TEXT(", right"));
		Test.AddInfo(
		    FString::Printf(TEXT("%s: %d of %d contacts in the stone, %.1f cm at most (%s), %.1f cm over it (%s), %d "
		                         "times up and down again, by %.1f cm (%s), slip %.1f cm (%s), %.2f s off the "
		                         "ground at rest"),
		                    *Foot, Log.Sunk, Log.Contacts, Log.InCm, *Log.InWhere, Log.OverCm, *Log.OverWhere,
		                    Log.Bounces, Log.BounceCm, *Log.BounceWhere, Log.SlipCm, *Log.SlipWhere, Log.OffSec));
		Test.TestTrue(Foot + TEXT(": there are contacts to judge"), Log.Contacts >= 8);
		Test.TestTrue(Foot + TEXT(": no sole stands more than 2 cm in the stone"), Log.InCm <= GInStoneCm);
		Test.TestTrue(Foot + TEXT(": no sole stands more than 3 cm over it"), Log.OverCm <= 3.0);
		Test.TestEqual(Foot + TEXT(": no foot goes up again between landing and lift-off"), Log.Bounces, 0);
		Test.TestTrue(Foot + TEXT(": no sole slips"), Log.SlipCm <= GMaxDriftCm);
		Test.TestTrue(Foot + TEXT(": at rest no foot is off the ground for more than 0.3 s"),
		              Log.OffSec <= GLongestHangSec);
	}
}

/** Up and down at three gaits and three frame rates, each from another distance. */
void CheckWays(FAutomationTestBase& Test, const FSoleLog (&Logs)[2], const FString& What)
{
	const FFootWay& Way = Logs[Logs[1].Way.Off > Logs[0].Way.Off ? 1 : 0].Way;
	Test.AddInfo(FString::Printf(TEXT("%s: a foot in the air goes %.2f of what it may in a frame (%s)"), *What, Way.Off,
	                             *Way.Where));
	Test.TestTrue(What + TEXT(": a foot in the air travels and is never placed"), Way.Off <= 1.0);
}

template <class TMakeBench> void CheckPublicFlight(FAutomationTestBase& Test, TMakeBench MakeBench)
{
	// Check the walking knee on both sides of the flight at every rate, and sample the faster gaits.
	struct FPublicCase
	{
		int32 GaitIdx;
		bool bUp;
		double Dt;
		double StartCm;
	};
	const FPublicCase Cases[] = {
	    {0, true, GTimeSteps[0], 0.0},   {0, true, GTimeSteps[1], 13.0},  {0, true, GTimeSteps[2], 26.0},
	    {0, false, GTimeSteps[0], 39.0}, {0, false, GTimeSteps[1], 52.0}, {0, false, GTimeSteps[2], 65.0},
	    {1, false, GTimeSteps[1], 13.0}, {2, true, GTimeSteps[2], 39.0},  {2, false, GTimeSteps[1], 65.0}};
	for (const FPublicCase& Case : Cases)
	{
		const FGaitRow& Gait = GGaits[Case.GaitIdx];
		const FFlightRun Run{&Gait, Case.bUp, Case.StartCm, Case.Dt};
		const FString What =
		    FString::Printf(TEXT("%s %s at %.0f fps"), Gait.Name, Case.bUp ? TEXT("up") : TEXT("down"), 1.0 / Case.Dt);
		FSoleLog Logs[2];
		Test.TestTrue(What + TEXT(": she arrives and stands"), MakeBench(Run, Logs));
		CheckSoles(Test, Logs, What);
		const double MostDeg = FMath::Max(Logs[0].KneeJumpDeg, Logs[1].KneeJumpDeg);
		Test.AddInfo(
		    FString::Printf(TEXT("%s: largest change of knee angle in one frame %.2f degrees"), *What, MostDeg));
		if (Gait.bWalk)
		{
			// Walking off the top used to take a knee from bent to locked in a single frame.
			const double LimitDeg = 24.0 * FMath::Max(1.0, 60.0 * Case.Dt);
			Test.TestTrue(What + TEXT(": neither knee snaps between treads"), MostDeg > 0.0 && MostDeg <= LimitDeg);
		}
		if (Case.Dt < 0.02) // At 30 fps an ordinary stride of a sprint is as long as that
		{
			CheckWays(Test, Logs, What);
		}
	}
}

/** Starts right at the flight, stops on it and changes of pace on it, on the stone players run on. */
template <class TMakeBench> void CheckWaysOnPublicFlight(FAutomationTestBase& Test, TMakeBench MakeBench)
{
	const TCHAR* const Names[] = {TEXT("starts at it"), TEXT("stops on it"), TEXT("changes pace on it")};
	struct FWayCase
	{
		int32 GaitIdx;
		bool bUp;
		EOnFlight Then;
		double Dt;
		double FromCm;
		double AfterCm;
	};
	// Orthogonal 4 runs covering all 3 gaits, both dirs, all 3 EOnFlight modes, and 60/120 fps.
	const FWayCase Cases[] = {{0, true, EOnFlight::GoesOn, 1.0 / 60.0, 45.0, 105.0},
	                          {1, false, EOnFlight::Stops, 1.0 / 60.0, 57.0, 140.0},
	                          {2, true, EOnFlight::ChangesPace, 1.0 / 120.0, 74.0, 180.0},
	                          {1, true, EOnFlight::GoesOn, 1.0 / 120.0, 90.0, 150.0}};
	for (const FWayCase& Case : Cases)
	{
		const FGaitRow& Gait = GGaits[Case.GaitIdx];
		FFlightRun Run{&Gait, Case.bUp, 0.0, Case.Dt};
		Run.FromCm = Case.FromCm;
		Run.Then = Case.Then;
		Run.AfterCm = Case.AfterCm;
		Run.MostSec = Case.Then == EOnFlight::GoesOn ? 1.8 : (Gait.bWalk ? 3.5 : 2.2);
		const FString What = FString::Printf(TEXT("%s %s, %s, from %.0f cm at %.0f fps"), Gait.Name,
		                                     Case.bUp ? TEXT("up") : TEXT("down"), Names[static_cast<int32>(Case.Then)],
		                                     Run.FromCm, 1.0 / Run.Dt);
		FSoleLog Logs[2];
		Test.TestTrue(What + TEXT(": it runs"), MakeBench(Run, Logs));
		CheckWays(Test, Logs, What);
	}
}
} // namespace

namespace
{
/** Her imported mesh on a plain actor, moved by the locomotion model over real boxes. */
class FAssetBench
{
public:
	explicit FAssetBench(USkeletalMesh* InMesh) : DrawnRig(RigOf(*InMesh))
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

	void ResetRun()
	{
		Model.Reset(0.0);
		Root = FVector::ZeroVector;
		Feet[0] = Feet[1] = FFootLog{};
		WorstFloatCm = 0.0;
		WorstBallCm = 0.0;
		Facing = FFacingLog{};
		Scores[0] = Scores[1] = FScoreLog{};
		Frames = 0;
		Disagreed = 0;
		ClockSec = 0.0;
		if (UMurimHeroAnimInstance* Instance = Anim())
		{
			Instance->SnapPose();
		}
	}

	void AddBox(const FVector& TopCentre, const FVector& Size, double PitchDeg = 0.0)
	{
		UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		FinishHeroAnimStaticMeshCompilation(Cube);
		AStaticMeshActor* Box = Scope.World->SpawnActor<AStaticMeshActor>();
		Box->SetMobility(EComponentMobility::Movable);
		Box->GetStaticMeshComponent()->SetStaticMesh(Cube);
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
		Model.Step(Dt, Intent, Ground);
		const FMurimVec2 Moved = AdvanceBody(Model, Dt, Root);
		Root.Z = Floor.BodyHeightAt(Root.X);
		Model.CommitResolved(Moved, 0.0, Dt);
		Pose(Model.GetMotion(), Dt);
	}

	void Pose(const FMurimHeroMotion& Motion, double Dt, bool bMeasure = true)
	{
		Actor->SetActorLocationAndRotation(Root, FRotator(0.0, Motion.FacingYawDeg, 0.0));
		Anim()->DriveWith(Motion);
		Mesh->TickAnimation(static_cast<float>(Dt), false);
		Mesh->RefreshBoneTransforms();
		ClockSec += Dt;
		if (bMeasure)
		{
			Facing.AddHips(Mesh->GetBoneLocation(TEXT("thigh_l")), Mesh->GetBoneLocation(TEXT("thigh_r")),
			               Motion.FacingYawDeg);
			for (int32 Side = 0; Side < 2; ++Side)
			{
				Measure(Feet[Side], Side == 0);
				if (Feet[Side].bWas)
				{
					Facing.AddSole(Mesh->GetBoneLocation(Side == 0 ? TEXT("foot_l") : TEXT("foot_r")),
					               Mesh->GetBoneLocation(Side == 0 ? TEXT("ball_l") : TEXT("ball_r")),
					               Motion.FacingYawDeg);
				}
			}
		}
		++Frames;
	}

	FMurimHeroFootReport Report(int32 Side) const
	{
		FMurimHeroFootReport Foot;
		Anim()->GetFootReport(Side == 0, Foot);
		return Foot;
	}

	double KneeDeg(int32 Side) const
	{
		return FClipLog::KneeDeg(DrawnRig.Legs[Side], Mesh->GetComponentSpaceTransforms());
	}

	/** A piece of the city, where it stands there. */
	bool AddCity(const TCHAR* Name)
	{
		UStaticMesh* const Piece =
		    LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Shuangjin/Meshes/%s"), Name));
		if (!Piece)
		{
			return false;
		}
		FinishHeroAnimStaticMeshCompilation(Piece);
		AStaticMeshActor* Placed = Scope.World->SpawnActor<AStaticMeshActor>();
		Placed->SetMobility(EComponentMobility::Movable);
		Placed->GetStaticMeshComponent()->SetStaticMesh(Piece);
		return true;
	}

	/** The skeleton of the imported mesh, bones in the mesh's own order. */
	static FMurimHeroRig RigOf(const USkeletalMesh& Mesh)
	{
		const FReferenceSkeleton& Skeleton = Mesh.GetRefSkeleton();
		TArray<FName> Names;
		TArray<int32> Parents;
		for (int32 Bone = 0; Bone < Skeleton.GetNum(); ++Bone)
		{
			Names.Add(Skeleton.GetBoneName(Bone));
			Parents.Add(Skeleton.GetParentIndex(Bone));
		}
		FMurimHeroRig Rig;
		Rig.Build(Names, Parents, Skeleton.GetRefBonePose());
		return Rig;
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
	FFacingLog Facing;
	FScoreLog Scores[2];
	int32 Frames = 0;
	int32 Disagreed = 0; // Frames in which GetFootReport and GetFootContact tell different stories
	double ClockSec = 0.0;

private:
	const FMurimHeroRig DrawnRig;

	void Measure(FFootLog& Log, bool bLeft)
	{
		FMurimHeroFootReport Report;
		const bool bPosed = Anim()->GetFootReport(bLeft, Report);
		if (bPosed)
		{
			Scores[bLeft ? 0 : 1].Add(Report, ClockSec);
		}
		FVector Sole;
		const bool bPlanted = Anim()->GetFootContact(bLeft, Sole);
		Disagreed += bPosed && Report.bHeld == bPlanted && Report.SoleCm == Sole ? 0 : 1;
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

/** True when even one clip is there. The others are then missing, which is a failure and not "nothing to check yet". */
bool HasAnyClip()
{
	for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
	{
		const TCHAR* Name = FMurimHeroClipSet::NameOf(static_cast<EMurimHeroClip>(Index));
		if (FPackageName::DoesPackageExist(FString(GHeroClipFolder) + Name))
		{
			return true;
		}
	}
	return false;
}

/** Her imported skeleton and clips for the benches that run without the engine around them. */
class FAssetKit final : public IHeroKit
{
public:
	explicit FAssetKit(USkeletalMesh& Mesh) : Rig(FAssetBench::RigOf(Mesh))
	{
		TArray<FBoneIndexType> All;
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			All.Add(static_cast<FBoneIndexType>(Bone));
		}
		Bones.InitializeTo(All, UE::Anim::FCurveFilterSettings(UE::Anim::ECurveFilterMode::DisallowAll), Mesh);
		for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
		{
			const TCHAR* Name = FMurimHeroClipSet::NameOf(static_cast<EMurimHeroClip>(Index));
			Sequences[Index] = LoadObject<UAnimSequence>(nullptr, *(FString(GHeroClipFolder) + Name));
		}
	}
	virtual const FMurimHeroRig& GetRig() const override
	{
		return Rig;
	}
	virtual void Fill(FMurimHeroClipSet& Out) const override
	{
		const bool bFacts = Out.LoadFacts();
		for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
		{
			Out.bLoaded[Index] = bFacts && Sequences[Index] != nullptr;
		}
	}
	virtual void Sample(EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal) const override
	{
		const UAnimSequence* Sequence = Sequences[static_cast<int32>(Clip)];
		if (!Sequence)
		{
			return;
		}
		FMemMark Mark(FMemStack::Get());
		FCompactPose Pose;
		Pose.SetBoneContainer(&Bones);
		Pose.ResetToRefPose();
		FBlendedCurve Curve;
		Curve.InitFrom(Bones);
		UE::Anim::FStackAttributeContainer Attributes;
		FAnimationPoseData Data(Pose, Curve, Attributes);
		Sequence->GetAnimationPose(
		    Data, FAnimExtractContext(FMath::Clamp(Time01, 0.0, 1.0) * static_cast<double>(Sequence->GetPlayLength())));
		for (const FCompactPoseBoneIndex Bone : Pose.ForEachBoneIndex())
		{
			OutLocal[Bones.MakeMeshPoseIndex(Bone).GetInt()] = Pose[Bone];
		}
	}

private:
	FMurimHeroRig Rig;
	FBoneContainer Bones;
	UAnimSequence* Sequences[GMurimHeroClipCount] = {}; // The mesh's anim instance keeps them loaded
};

/** Every clip has to be in use. Each one that is missing or refused is an error of its own, by name. */
bool CheckClipsOnBench(FAutomationTestBase& Test, const FAssetBench& Bench)
{
	const UMurimHeroAnimInstance* Anim = Bench.Anim();
	if (!Test.TestNotNull(TEXT("The mesh has the hero's anim instance"), Anim))
	{
		return false;
	}
	TArray<FString> Unused;
	Anim->GetUnusedClips(Unused);
	for (const FString& Line : Unused)
	{
		Test.AddError(FString::Printf(TEXT("Hero clip %s"), *Line));
	}
	Test.AddInfo(FString::Printf(TEXT("%d of %d clips in use"), Anim->GetClipsInUse(), GMurimHeroClipCount));
	return Test.TestEqual(TEXT("Clips in use"), Anim->GetClipsInUse(), GMurimHeroClipCount);
}

/** The outside foot still points along the approach. She has to move over it without sinking or letting go. */
void CheckJogCorners(FAutomationTestBase& Test, FAssetBench& Bench, int32 Pelvis)
{
	for (const double Dt : GTimeSteps)
	{
		for (const double Way : {-1.0, 1.0})
		{
			Bench.ResetRun();
			FMurimHeroIntent Intent;
			Intent.MoveDir = FMurimVec2{1.0, 0.0};
			// At 3.4 seconds the right-angle cut used to pull her down by over 5 cm at 30 and 60 Hz.
			const int32 Cut = FMath::RoundToInt32(3.4 / Dt);
			const int32 End = Cut + FMath::RoundToInt32(1.6 / Dt);
			double Straight = UE_BIG_NUMBER;
			double Turn = UE_BIG_NUMBER;
			for (int32 Frame = 0; Frame < End; ++Frame)
			{
				if (Frame == Cut)
				{
					Intent.MoveDir = FMurimVec2{0.0, Way};
				}
				Bench.Step(Intent, Dt);
				if (Frame * Dt >= 1.0)
				{
					double& Lowest = Frame < Cut ? Straight : Turn;
					Lowest = FMath::Min(Lowest, Bench.Mesh->GetComponentSpaceTransforms()[Pelvis].GetLocation().Z);
				}
			}
			const FString What = FString::Printf(TEXT("Jog corner %.0f at %.0f fps"), 90.0 * Way, 1.0 / Dt);
			Test.AddInfo(FString::Printf(TEXT("%s: hips %.2f cm straight and %.2f cm turning"), *What, Straight, Turn));
			Test.TestTrue(What + TEXT(": she stays upright over the outside foot"), Turn >= Straight - GMaxTurnDropCm);
			CheckScore(Test, Bench.Scores, What);
		}
	}
}

/** Sprint reversals led by either foot: she turns once, her feet hold and her hair stays on her back. */
void CheckReversals(FAutomationTestBase& Test, USkeletalMesh* Mesh, FAssetBench& Bench)
{
	constexpr double Dt = 1.0 / 60.0;
	const FMurimHeroRig Rig = FAssetBench::RigOf(*Mesh);
	if (!Test.TestTrue(TEXT("The imported skeleton has every bone the solvers need"), Rig.IsUsable()))
	{
		return;
	}
	Bench.ResetRun();
	FCodeFloor Flat;
	Bench.Floor = Flat;
	Bench.AddBox(FVector::ZeroVector, FVector(20000.0, 20000.0, 50.0));
	FHairLog Hair(Rig);
	FLockLog Locks(Rig);
	FMurimHeroIntent Intent;
	Intent.bSprint = true;
	for (int32 Leg = 0; Leg < 4; ++Leg)
	{
		Intent.MoveDir = FMurimVec2{Leg % 2 == 0 ? 1.0 : -1.0, 0.0};
		const int32 Frames = 66 + 6 * Leg; // Alternating left/right reversal points in the stride
		for (int32 Frame = 0; Frame < Frames; ++Frame)
		{
			Bench.Step(Intent, Dt);
			Hair.Add(Bench.Mesh->GetComponentSpaceTransforms());
			Locks.Add(Bench.Mesh->GetComponentSpaceTransforms(), FString::Printf(TEXT("run %d"), Leg));
		}
	}
	Test.AddInfo(
	    FString::Printf(TEXT("Sprint reversals: hips at most %.0f degrees off her facing, held feet drift %.2f cm"),
	                    Bench.Facing.WorstHips, FMath::Max(Bench.Feet[0].WorstDriftCm, Bench.Feet[1].WorstDriftCm)));
	Test.TestTrue(TEXT("Sprint reversals: the hips turn with her and never spin round"),
	              Bench.Facing.WorstHips < GMaxHipsOffDeg);
	CheckHair(Test, Hair, TEXT("Sprint reversals"));
	CheckLocks(Test, Locks, TEXT("Sprint reversals"), 0);
	CheckFloor(Test, Bench.Scores, TEXT("Sprint reversals"), nullptr, 0.15);
	CheckJogCorners(Test, Bench, Rig.Pelvis);
}

/** The same rise out of a corner at 30 and at 60 fps. The top of it is flat, so the time of the peak says little. */
void CheckCornerAtBothRates(FAutomationTestBase& Test, const TCHAR* Gait, TConstArrayView<double> LookSec,
                            const TArray<double> (&Seen)[2], const double (&RisenSec)[2])
{
	constexpr double MostApartDeg = 3.5;   // Measured 2.7, at a sprint after 0.10 and 0.15 s
	constexpr double MostApartSec = 0.025; // Measured 0.019. A frame at 30 fps is longer
	const int32 Looks = LookSec.Num();
	if (!Test.TestTrue(FString(Gait) + TEXT(" corner: seen at every time"),
	                   Seen[0].Num() == Looks && Seen[1].Num() == Looks))
	{
		return;
	}
	for (int32 Index = 0; Index < Looks; ++Index)
	{
		const FString What =
		    FString::Printf(TEXT("%s corner after %.2f s: hair %.1f degrees off at 30 fps, %.1f at 60"), Gait,
		                    LookSec[Index], Seen[0][Index], Seen[1][Index]);
		Test.AddInfo(What);
		Test.TestTrue(What, FMath::Abs(Seen[0][Index] - Seen[1][Index]) < MostApartDeg);
	}
	const FString Rises = FString::Printf(TEXT("%s corner: hair passes 35 degrees after %.3f s at 30 fps, %.3f at 60"),
	                                      Gait, RisenSec[0], RisenSec[1]);
	Test.AddInfo(Rises);
	Test.TestTrue(Rises,
	              FMath::Abs(RisenSec[0] - RisenSec[1]) < MostApartSec && RisenSec[0] > 0.0 && RisenSec[1] > 0.0);
}

/** Her hair with her own clips and arms: it streams, waves with the stride and flies out of a corner, clear of her. */
void CheckHairOnMesh(FAutomationTestBase& Test, USkeletalMesh* Mesh)
{
	const FMurimHeroRig Rig = FAssetBench::RigOf(*Mesh);
	const int32 Tip = Rig.Find(TEXT("hair_back_06"));
	const FVector Right = MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetRightVector();
	FAssetBench Bench(Mesh);
	Bench.AddBox(FVector::ZeroVector, FVector(20000.0, 20000.0, 50.0));
	const double LookSec[] = {0.1, 0.15, 0.2, 0.25, 0.3}; // Since she was asked to turn
	constexpr double RisesToDeg = 35.0;
	for (const bool bSprint : {false, true})
	{
		TArray<double> Seen[2]; // The angle at each of these times, at 30 and at 60 fps
		double RisenSec[2] = {};
		for (const double Dt : {1.0 / 30.0, 1.0 / 60.0})
		{
			const int32 Rate = Dt > 0.02 ? 0 : 1;
			double LastDeg = 0.0;
			Bench.ResetRun();
			FHairLog Body(Rig);
			FLockLog Locks(Rig);
			FMurimHeroIntent Intent;
			Intent.bSprint = bSprint;
			double Sum = 0.0;
			int32 Count = 0;
			double Leftmost = UE_BIG_NUMBER;
			double Rightmost = -UE_BIG_NUMBER;
			double Peak = 0.0;
			double HighSec = 0.0; // Until it is back within 5 degrees of the straight run
			for (int32 Frame = 0; Frame * Dt < 4.2; ++Frame)
			{
				const double Sec = Frame * Dt - 2.2; // Since the corner. A second later she stops
				Intent.MoveDir = Sec < -1.0e-6 ? FMurimVec2{1.0, 0.0} : FMurimVec2{0.0, Sec < 1.0 ? 1.0 : 0.0};
				Bench.Step(Intent, Dt);
				const TArray<FTransform>& Pose = Bench.Mesh->GetComponentSpaceTransforms();
				Body.Add(Pose);
				Locks.Add(Pose, FString::Printf(TEXT("%.2f s after the corner"), Sec), Frame > 0 ? Dt : 0.0);
				const double Deg = SwingDeg(Rig, Pose);
				if (Sec > -1.4 && Sec < -1.0e-6)
				{
					Sum += Deg;
					++Count;
					const double Side = FVector::DotProduct(Pose[Tip].GetLocation(), Right);
					Leftmost = FMath::Min(Leftmost, Side);
					Rightmost = FMath::Max(Rightmost, Side);
				}
				else if (Sec > -1.0e-6 && Sec < 0.9)
				{
					// This frame shows her a whole frame after its start, and between two frames the angle goes evenly.
					const auto Passed = [&](double At) { return Sec < At + 1.0e-6 && Sec + Dt >= At + 1.0e-6; };
					for (const double At : LookSec)
					{
						if (Passed(At))
						{
							Seen[Rate].Add(FMath::Lerp(LastDeg, Deg, (At - Sec) / Dt));
						}
					}
					if (RisenSec[Rate] == 0.0 && Deg >= RisesToDeg)
					{
						RisenSec[Rate] = Sec + Dt * FMath::Clamp((RisesToDeg - LastDeg) / (Deg - LastDeg), 0.0, 1.0);
					}
					Peak = FMath::Max(Peak, Deg);
					HighSec = Deg > Sum / Count + 5.0 ? Sec : HighSec;
				}
				LastDeg = Deg;
			}
			const FString What = FString::Printf(TEXT("%s with her own arms at %.0f fps"),
			                                     bSprint ? TEXT("Sprint") : TEXT("Jog"), 1.0 / Dt);
			const double Steady = Sum / Count;
			const double Wave = Rightmost - Leftmost;
			Test.AddInfo(FString::Printf(TEXT("%s: hair %.1f degrees off her back, ends wave %.1f cm, %.1f degrees "
			                                  "at most after a corner, back after %.2f s"),
			                             *What, Steady, Wave, Peak, HighSec));
			Test.TestTrue(What + TEXT(": it streams"),
			              Steady > (bSprint ? 24.0 : 19.0) && Steady < (bSprint ? 32.0 : 26.0));
			Test.TestTrue(What + TEXT(": it waves with the stride"),
			              Wave > (bSprint ? 16.0 : 9.0) && Wave < (bSprint ? 28.0 : 19.0));
			Test.TestTrue(What + TEXT(": it flies out of a corner"), Peak > 38.0 && Peak < 52.0);
			Test.TestTrue(What + TEXT(": and comes down again"), HighSec < 0.5);
			CheckHair(Test, Body, What);
			CheckLocks(Test, Locks, What, 0);
		}
		CheckCornerAtBothRates(Test, bSprint ? TEXT("Sprint") : TEXT("Jog"), LookSec, Seen, RisenSec);
	}
}

/** The first link beside her face is short. Turning back again and again must not flip it over from one frame to the
 * next. */
void CheckFaceLocks(FAutomationTestBase& Test, USkeletalMesh* Mesh)
{
	constexpr double Dt = 1.0 / 30.0;
	const FMurimHeroRig Rig = FAssetBench::RigOf(*Mesh);
	FAssetBench Bench(Mesh);
	Bench.AddBox(FVector::ZeroVector, FVector(90000.0, 90000.0, 50.0));
	Bench.ResetRun();
	const int32 Links[2] = {Rig.Find(TEXT("hair_sidel_01")), Rig.Find(TEXT("hair_sider_01"))};
	FQuat Last[2] = {FQuat::Identity, FQuat::Identity};
	FVector LastStep[2] = {FVector::ZeroVector, FVector::ZeroVector};
	FRandomStream Dice(11);
	FMurimHeroIntent Intent;
	Intent.MoveDir = FMurimVec2{1.0, 0.0};
	double LeftSec = 0.5;
	double Yaw = 0.0;
	double WorstDeg = 0.0;
	double WorstSec = 0.0;
	for (int32 Frame = 0; Frame * Dt < 24.0; ++Frame)
	{
		LeftSec -= Dt;
		if (LeftSec <= 0.0)
		{
			const double Kind = Dice.FRand();
			LeftSec = Dice.FRandRange(0.12, 0.9);
			Yaw += Kind < 0.45 ? 180.0 : Dice.FRandRange(-135.0, 135.0);
			Intent.bSprint = Dice.FRand() < 0.5;
			const FVector Way = MurimHeroMath::YawQuat(Yaw).GetForwardVector();
			Intent.MoveDir = Kind > 0.9 ? FMurimVec2{0.0, 0.0} : FMurimVec2{Way.X, Way.Y};
		}
		Bench.Step(Intent, Dt);
		const TArray<FTransform>& Pose = Bench.Mesh->GetComponentSpaceTransforms();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FQuat Now = Pose[Rig.Parents[Links[Side]]].GetRotation().Inverse() * Pose[Links[Side]].GetRotation();
			FQuat Turn = Now * Last[Side].Inverse();
			Turn.EnforceShortestArcWith(FQuat::Identity);
			const FVector Step = Turn.ToRotationVector() * FMath::RadiansToDegrees(1.0);
			const double Jump = Frame > 2 ? 0.5 * FVector::Dist(Step, LastStep[Side]) : 0.0;
			WorstSec = Jump > WorstDeg ? Frame * Dt : WorstSec;
			WorstDeg = FMath::Max(WorstDeg, Jump);
			Last[Side] = Now;
			LastStep[Side] = Step;
		}
	}
	const FString Said = FString::Printf(TEXT("Turning back at random at 30 fps: a lock beside her face jumps %.1f "
	                                          "degrees at most, at %.2f s"),
	                                     WorstDeg, WorstSec);
	Test.AddInfo(Said);
	Test.TestTrue(Said, WorstDeg < 12.0);
}

/** Check the director in isolation. Give it the clip windows and supply the standing foot ourselves. */
void CheckJogDirector(FAutomationTestBase& Test)
{
	FMurimHeroClipSet Clips;
	if (!Test.TestTrue(TEXT("The director has the contact windows"), Clips.LoadFacts()))
	{
		return;
	}
	for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
	{
		Clips.bLoaded[Index] = Clips.Facts[Index].bListed;
		Clips.Feet[Index].bMeasured = true; // Neutral prints. The tests below measure her actual feet on the mesh.
	}
	constexpr double Dt = 1.0 / 60.0;
	FMurimHeroMotion Motion;
	Motion.Gait = EMurimHeroGait::Jog;
	Motion.Phase = EMurimHeroPhase::Pivot;
	Motion.SpeedCmPerSec = 350.0;
	for (const double Sign : {-1.0, 1.0})
	{
		FMurimHeroAnimDirector Turn;
		Motion.PivotTurnSign = Sign;
		Motion.Stride01 = Sign > 0.0 ? 0.75 : 0.25;
		Motion.TorsoYawDeg = -25.0 * Sign; // Still coming back from the previous turn
		const EMurimHeroClip Clip = Sign > 0.0 ? EMurimHeroClip::JogPivotL : EMurimHeroClip::JogPivotR;
		const FMurimHeroScore& Score = Turn.Step(Clips, Motion, Dt);
		Test.TestTrue(TEXT("A reversal plants for the new direction"), Score.Samples[0].Clip == Clip);
		const FMurimHeroFootPlan& Tail = Score.Feet[Sign > 0.0 ? 1 : 0];
		Test.TestTrue(TEXT("The opening pivot contact is scored before the solve"), Tail.bPlant && !Tail.bOwnSteps);
	}

	FMurimHeroAnimDirector Director;
	FMurimHeroStance Stance;
	Stance.bStands[0] = true;
	Motion = FMurimHeroMotion{};
	Motion.Gait = EMurimHeroGait::Jog;
	Motion.Phase = EMurimHeroPhase::Start;
	Motion.Stride01 = 0.99; // Left foot about to strike
	Motion.SpeedCmPerSec = 30.0;
	Director.Step(Clips, Motion, Dt, false, Stance);
	Motion.SpeedCmPerSec = 380.0;
	Stance.AtCm[0].X = -48.0;
	Test.TestFalse(TEXT("An outstretched foot lifts"), Director.Step(Clips, Motion, Dt, false, Stance).Feet[0].bPlant);
	Stance.bStands[0] = false;
	Motion.Phase = EMurimHeroPhase::Stop;
	Motion.SpeedCmPerSec = 350.0;
	const FMurimHeroScore& Stop = Director.Step(Clips, Motion, Dt, false, Stance);
	Test.TestTrue(TEXT("The left foot has to come down to brake"),
	              Stop.Samples[0].Clip == EMurimHeroClip::JogStopL && !Stop.Feet[0].bPlant);
	for (int32 Frame = 0; Frame < 9; ++Frame)
	{
		Director.Step(Clips, Motion, Dt, false, Stance);
	}
	Test.TestTrue(TEXT("The skipped start contact cannot cancel the braking step"), Director.GetScore().Feet[0].bPlant);
	Test.TestFalse(TEXT("A timed braking step cannot depend on whether the solver planted it"),
	               Director.GetScore().Feet[0].bOwnSteps);

	// A swing with 40 ms to go must land on the third 60 Hz frame, including the frame that changes clips.
	FMurimHeroAnimDirector Clock;
	Motion = FMurimHeroMotion{};
	Motion.Gait = EMurimHeroGait::Jog;
	Motion.Phase = EMurimHeroPhase::Steady;
	Motion.SpeedCmPerSec = 380.0;
	Motion.StepsPerSec = 3.0;
	Motion.Stride01 = 0.94;
	const double LeftSec = Clock.Step(Clips, Motion, Dt).Feet[0].SecToStrike;
	Test.TestTrue(TEXT("The left foot is 40 ms from landing"), FMath::IsNearlyEqual(LeftSec, 0.04, 1.0e-6));
	Motion.Phase = EMurimHeroPhase::Stop;
	Motion.SpeedCmPerSec = 350.0;
	for (int32 Frame = 1; Frame <= 3; ++Frame)
	{
		const FMurimHeroScore& Brake = Clock.Step(Clips, Motion, Dt);
		Test.TestTrue(TEXT("Braking keeps the previous strike on time"),
		              Brake.Samples[0].Clip == EMurimHeroClip::JogStopL && !Brake.Feet[0].bOwnSteps &&
		                  Brake.Feet[0].WantsGround() == (Frame * Dt >= LeftSec));
	}
}

/** A start that the player turns into another gait, by what the director plays in every frame. */
void CheckChangedStarts(FAutomationTestBase& Test)
{
	for (const double Dt : GTimeSteps)
	{
		for (const double PressSec : {0.04, 0.07, 0.12, 0.3, 0.45})
		{
			for (const bool bToSprint : {true, false})
			{
				const FString What = FString::Printf(TEXT("%s start, %s after %.2f s at %.0f fps"),
				                                     bToSprint ? TEXT("Jog") : TEXT("Sprint"),
				                                     bToSprint ? TEXT("sprint") : TEXT("jog"), PressSec, 1.0 / Dt);
				FHeroBench Bench;
				Bench.Run(0.5, Dt);
				Bench.ClearLog();
				double WasSec = 0.0;
				bool bWasStart = false;
				bool bLooped = false;
				int32 Sources = 0;
				double LastSprint = -1.0;
				double MostStep = 0.0;
				for (int32 Frame = 0; Frame < FMath::RoundToInt32(1.2 / Dt); ++Frame)
				{
					Bench.Go(0.0, (Frame * Dt >= PressSec) == bToSprint, false);
					Bench.Step(Dt);
					const FMurimHeroScore& Score = Bench.Core.GetInput().Score;
					const FMurimHeroSample& First = Score.Samples[0];
					const bool bStart =
					    First.Clip == EMurimHeroClip::JogStart || First.Clip == EMurimHeroClip::SprintStart;
					if (bStart)
					{
						const double Sec = First.Time01 * Bench.Core.Clips.Fact(First.Clip).DurationSec;
						Test.TestTrue(What + TEXT(": the start never begins again"), !bWasStart || Sec > WasSec);
						Test.TestFalse(What + TEXT(": no loop comes before the start is over"), bLooped);
						WasSec = Sec;
					}
					bWasStart |= bStart;
					bLooped |= bWasStart && !bStart;
					Sources += Score.bNewSource ? 1 : 0;
					double Sprint = 0.0;
					for (int32 Index = 0; Index < Score.SampleCount; ++Index)
					{
						Sprint +=
						    Score.Samples[Index].Clip == EMurimHeroClip::Sprint ? Score.Samples[Index].Weight : 0.0;
					}
					if (bLooped && LastSprint >= 0.0)
					{
						MostStep = FMath::Max(MostStep, FMath::Abs(Sprint - LastSprint));
					}
					LastSprint = bLooped ? Sprint : -1.0;
				}
				Test.AddInfo(FString::Printf(TEXT("%s: %d sources, the sprint's share moves %.2f in a frame, fastest "
				                                  "joint %.0f deg/s (%s)"),
				                             *What, Sources, MostStep, Bench.WorstTurnDegPerSec,
				                             *Bench.WorstBone.ToString()));
				Test.TestTrue(What + TEXT(": the loops come in with the pace"), MostStep < 0.3);
				Test.TestTrue(What + TEXT(": no joint snaps"), Bench.WorstTurnDegPerSec < GMaxJointDegPerSec);
				Test.TestTrue(What + TEXT(": a planted foot stays within 3 cm"), Bench.Drift() <= GMaxDriftCm);
			}
		}
	}
}

/** In one frame, at a wall. The gaits swapped at once turned a calf by 57, 54 and 35 to 48 degrees. */
double MostJointDeg(double Dt)
{
	return Dt > 0.02 ? 40.0 : Dt > 0.01 ? 24.0 : 14.0;
}
/**
 * In one frame. Arms carried over as quickly as the legs left their way by 23, 8 and 3 degrees out of a jog, and by 21,
 * 11 and 5 out of a sprint while a clip that had only just begun was taken to come from a standstill.
 */
double MostCarryDeg(double Dt)
{
	return Dt > 0.02 ? 17.0 : Dt > 0.01 ? 6.2 : 2.7;
}

/** A wall takes her speed in one frame. Her head may not nod with it. */
void CheckHeadAtAWall(FAutomationTestBase& Test)
{
	for (const double Dt : GTimeSteps)
	{
		for (const bool bSprint : {false, true})
		{
			FHeroBench Bench;
			Bench.Go(0.0, bSprint, false);
			Bench.Run(1.5, Dt);
			TArray<FTransform> Last;
			double Joint = 0.0;
			FString JointName;
			const auto HeadOf = [&Bench]()
			{ return Bench.Core.GetPoser().GetComponent()[Bench.Rig.Head].GetRotation(); };
			FQuat Head = HeadOf();
			double Before = 0.0;
			double After = 0.0;
			for (int32 Frame = 0; Frame < FMath::RoundToInt32(0.6 / Dt); ++Frame)
			{
				const bool bBlocked = Frame * Dt >= 0.3;
				Bench.MostCmPerSec = bBlocked ? 30.0 : 1.0e6;
				Last = Bench.Core.GetPoser().GetLocal();
				Bench.Step(Dt);
				for (int32 Bone = 1; bBlocked && Bone < Bench.Rig.Num(); ++Bone)
				{
					const FString Name = Bench.Rig.Names[Bone].ToString();
					const double Turn = FMath::RadiansToDegrees(
					    Last[Bone].GetRotation().AngularDistance(Bench.Core.GetPoser().GetLocal()[Bone].GetRotation()));
					// No skin hangs on the helper bones
					if (!Bench.bIsHairBone[Bone] && !Name.StartsWith(TEXT("ik_")) && Turn > Joint)
					{
						Joint = Turn;
						JointName = Name;
					}
				}
				double& Most = bBlocked ? After : Before;
				Most = FMath::Max(Most, FMath::RadiansToDegrees(Head.AngularDistance(HeadOf())) / (60.0 * Dt));
				Head = HeadOf();
			}
			Test.AddInfo(
			    FString::Printf(TEXT("%s into a wall at %.0f fps: the head turns %.2f degrees in a sixtieth of "
			                         "a second, %.2f before, a joint at most %.1f degrees in a frame (%s)"),
			                    bSprint ? TEXT("Sprint") : TEXT("Jog"), 1.0 / Dt, After, Before, Joint, *JointName));
			Test.TestTrue(TEXT("The head does not nod at a wall"), After < 2.5);
			Test.TestTrue(TEXT("The gaits do not swap in one frame at a wall"), Joint < MostJointDeg(Dt));
		}
	}
}

/** Arms and neck when a stop or a new start cuts in: how far a joint is from where its last frame was taking it. */
void CheckUpperBodyCarries(FAutomationTestBase& Test)
{
	const TCHAR* const Joints[] = {TEXT("upperarm_l"), TEXT("upperarm_r"), TEXT("lowerarm_l"),
	                               TEXT("lowerarm_r"), TEXT("neck_01"),    TEXT("neck_02")};
	for (const double Dt : GTimeSteps)
	{
		for (int32 Gait = 1; Gait < 3; ++Gait)
		{
			double Most = 0.0;
			FString Where;
			for (int32 Run = 0; Run < 6; ++Run)
			{
				FHeroBench Bench;
				TArray<FTransform> Older;
				TArray<FTransform> Last;
				const auto Watch = [&](double Seconds, const TCHAR* While)
				{
					for (int32 Frame = 0; Frame < FMath::RoundToInt32(Seconds / Dt); ++Frame)
					{
						Older = Last;
						Last = Bench.Core.GetPoser().GetLocal();
						Bench.Step(Dt);
						for (const TCHAR* Joint : Joints)
						{
							const int32 Bone = Bench.Rig.Find(Joint);
							if (Older.IsEmpty() || Bone == INDEX_NONE)
							{
								continue;
							}
							const FQuat Was = Last[Bone].GetRotation();
							const FQuat Goes = Was * Older[Bone].GetRotation().Inverse() * Was;
							const double Off = FMath::RadiansToDegrees(
							    Goes.AngularDistance(Bench.Core.GetPoser().GetLocal()[Bone].GetRotation()));
							Where = Off > Most
							            ? FString::Printf(
							                  TEXT("%s, %s %d after %.3f s, %s"), Joint, While, Run, (Frame + 1) * Dt,
							                  FMurimHeroClipSet::NameOf(Bench.Core.GetInput().Score.Samples[0].Clip))
							            : Where;
							Most = FMath::Max(Most, Off);
						}
					}
				};
				Bench.Go(0.0, GGaits[Gait].bSprint, false);
				Bench.Run(1.4 + 0.05 * Run, Dt);
				Bench.Halt();
				Watch(0.1 + 0.03 * Run, TEXT("stop"));
				Bench.Go(0.0, GGaits[Gait].bSprint, false);
				Watch(0.5, TEXT("start again"));
			}
			const FString What =
			    FString::Printf(TEXT("%s stopped and started again at %.0f fps"), GGaits[Gait].Name, 1.0 / Dt);
			Test.AddInfo(
			    FString::Printf(TEXT("%s: arms and neck leave their way by %.1f degrees (%s)"), *What, Most, *Where));
			Test.TestTrue(What + TEXT(": arms and neck go over without a pop"), Most < MostCarryDeg(Dt));
		}
	}
}

/** A tap on the key is over in a moment. She leans into it as far as it carries her, and not into a whole start. */
void CheckTapsLeanLess(FAutomationTestBase& Test)
{
	for (const double Dt : GTimeSteps)
	{
		for (int32 Gait = 1; Gait < 3; ++Gait)
		{
			const auto MostLeanCm = [&](double HoldSec)
			{
				FHeroBench Bench;
				Bench.Run(1.5, Dt);
				const int32 Chest = Bench.Rig.Find(TEXT("spine_05"));
				const auto LeanCm = [&]()
				{
					const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
					return FVector::Dist2D(Pose[Chest].GetLocation(), Pose[Bench.Rig.Pelvis].GetLocation());
				};
				double Most = 0.0;
				for (int32 Frame = 0; Frame < FMath::RoundToInt32(0.5 / Dt); ++Frame)
				{
					if ((Frame + 0.5) * Dt < HoldSec)
					{
						Bench.Go(0.0, GGaits[Gait].bSprint, false);
					}
					else
					{
						Bench.Halt();
					}
					Bench.Step(Dt);
					Most = FMath::Max(Most, LeanCm());
				}
				return Most;
			};
			const double Tapped = MostLeanCm(0.1);
			const double Started = MostLeanCm(1.0);
			const FString What = FString::Printf(TEXT("%s at %.0f fps: her chest goes %.1f cm ahead in a tap and %.1f "
			                                          "cm in a start"),
			                                     GGaits[Gait].Name, 1.0 / Dt, Tapped, Started);
			Test.AddInfo(What);
			Test.TestTrue(What, Tapped < 0.7 * Started);
		}
	}
}

/** Everything the lean does, on her own proportions and with her own arms. */
void CheckLeanOnMesh(FAutomationTestBase& Test, USkeletalMesh& Mesh)
{
	const FAssetKit Kit(Mesh);
	TGuardValue<const IHeroKit*> Guard(GHeroKit, &Kit);
	CheckLeanInCorners(Test);
	CheckLeanWithPace(Test);
	CheckLeanInterrupted(Test);
	CheckNoLeanElsewhere(Test);
	CheckChangedStarts(Test);
	CheckTapsLeanLess(Test);
	CheckHeadAtAWall(Test);
	CheckUpperBodyCarries(Test);
}

/** One run only. A foot standing at the end of a stop cannot share its anchor with the next run. */
struct FBrakeLog
{
	FScoreLog Feet[2];
	double Knees[2] = {};
	double Hardest = 0.0;
	double Lowest = UE_BIG_NUMBER;
	double FirstHoldSec = UE_BIG_NUMBER;
	double Slowest = UE_BIG_NUMBER;
	bool bHeldAtSlowest = false;
	int32 Standing = 0;

	void Add(const FAssetBench& Bench, const FMurimHeroRig& Rig, double Sec)
	{
		const TArray<FTransform>& Pose = Bench.Mesh->GetComponentSpaceTransforms();
		Lowest = FMath::Min(Lowest, Pose[Rig.Pelvis].GetLocation().Z);
		Standing = 0;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const double Knee = FClipLog::KneeDeg(Rig.Legs[Side], Pose);
			Hardest = Sec > 0.0 ? FMath::Max(Hardest, FMath::Abs(Knee - Knees[Side])) : Hardest;
			Knees[Side] = Knee;
			const FMurimHeroFootReport Foot = Bench.Report(Side);
			Feet[Side].Add(Foot, Sec);
			if (Sec > 0.0 && Foot.bHeld && FMath::Abs(Foot.SoleCm.Z - Foot.FloorZCm) <= GStepClearCm)
			{
				FirstHoldSec = FMath::Min(FirstHoldSec, Sec);
				++Standing;
			}
		}
		// The first minimum brackets the change of direction, even when no frame falls exactly at zero.
		const double Speed = Bench.Model.GetMotion().SpeedCmPerSec;
		if (Sec > 0.0 && Speed < Slowest - UE_DOUBLE_SMALL_NUMBER)
		{
			Slowest = Speed;
			bHeldAtSlowest = Standing > 0;
		}
	}

	void Check(FAutomationTestBase& Test, const FString& What, double MostKneeDeg, bool bStops, int32 Gait)
	{
		Test.TestTrue(What + TEXT(": no knee is flung"), Hardest <= MostKneeDeg);
		if (bStops || Gait == 1) // Sprint pivots have a deep crouch of their own
		{
			Test.TestTrue(What + TEXT(": she does not crouch"), Lowest >= 74.0);
		}
		if (Gait != 0)
		{
			const FMurimHeroMovementConfig Config;
			const double StopSec = Gait == 1 ? Config.JogStopSec : Config.SprintStopSec;
			Test.TestTrue(What + TEXT(": she has support while braking"),
			              FirstHoldSec <= StopSec + UE_DOUBLE_SMALL_NUMBER);
		}
		Test.TestTrue(What + TEXT(": a sole holds as she stops or changes direction"), bHeldAtSlowest);
		if (bStops)
		{
			Test.TestEqual(What + TEXT(": she settles on both feet"), Standing, 2);
		}
		for (int32 Side = 0; Side < 2; ++Side)
		{
			FScoreLog& Log = Feet[Side];
			Log.Floor.End();
			const FString Foot = What + (Side == 0 ? TEXT(", left") : TEXT(", right"));
			Test.TestTrue(Foot + TEXT(": measured a planted contact"), Log.Held > 0 && Log.NoFloor == 0);
			Test.TestEqual(Foot + TEXT(": no early step"), Log.Steps, 0);
			Test.TestEqual(Foot + TEXT(": no late plant"), Log.BeganInAir, 0);
			Test.TestTrue(Foot + TEXT(": no planted drift"), Log.WorstDriftCm <= GMaxDriftCm);
			Test.TestTrue(Foot + TEXT(": no sole slides"), Log.WorstSlideCm <= GMaxDriftCm);
			Test.TestTrue(Foot + TEXT(": no drag by height alone"), Log.Floor.WorstDragCm <= GMaxDriftCm);
		}
	}
};

struct FBrakeRun
{
	double Sec;
	double Yaw;
};

TArray<FBrakeRun> BrakeRuns(int32 Gait, bool bTurns)
{
	if (Gait == 2 && bTurns)
	{
		// Both pivot sides, including the stride just after she reaches full speed.
		return {{0.25, 180.0}, {0.35, -170.0}, {0.35, 170.0}, {16.0 / 30.0, -170.0}, {0.7, 170.0}};
	}
	TArray<FBrakeRun> Runs;
	for (int32 Run = 0; Run < 12; ++Run)
	{
		Runs.Add(FBrakeRun{2.0 + 0.05 * Run, 180.0});
	}
	if (Gait == 1)
	{
		// Interrupt the start, then catch the last swing just as the foot commits to land.
		Runs.Add(FBrakeRun{0.1, 180.0});
		Runs.Add(FBrakeRun{0.267, 180.0});
		Runs.Add(FBrakeRun{0.5, -170.0});
		Runs.Add(FBrakeRun{0.55, 170.0});
		if (bTurns)
		{
			Runs.Add(FBrakeRun{0.5, 170.0});
			Runs.Add(FBrakeRun{2.025, 170.0});
		}
	}
	else if (Gait == 2)
	{
		Runs.Add(FBrakeRun{0.5, 0.0}); // The first sprint stride must carry the hips through the stop.
	}
	return Runs;
}

/** Stops and reversals at every gait and from many points of the stride: feet in time, no knee flung, no crouch. */
void CheckStopsAndReversals(FAutomationTestBase& Test, USkeletalMesh* Mesh)
{
	CheckJogDirector(Test);
	constexpr double MostKneeDeg[] = {22.0, 27.0, 50.0}; // Per 60 Hz frame, by gait
	const FMurimHeroRig Rig = FAssetBench::RigOf(*Mesh);
	for (const double Dt : GTimeSteps)
	{
		for (int32 Gait = 0; Gait < 3; ++Gait)
		{
			for (const bool bTurns : {false, true})
			{
				if (bTurns && Gait == 0)
				{
					continue;
				}
				double Hardest = 0.0;
				double Lowest = UE_BIG_NUMBER;
				for (const FBrakeRun& Run : BrakeRuns(Gait, bTurns))
				{
					const double RunSec = Run.Sec;
					const double Yaw = Run.Yaw;
					FAssetBench Bench(Mesh);
					Bench.AddBox(FVector::ZeroVector, FVector(20000.0, 20000.0, 50.0));
					FMurimHeroIntent Intent;
					Intent.MoveDir = FMurimVec2{1.0, 0.0};
					Intent.bSprint = GGaits[Gait].bSprint;
					Intent.bWalk = GGaits[Gait].bWalk;
					for (int32 Frame = 0; Frame < FMath::RoundToInt32(RunSec / Dt); ++Frame)
					{
						Bench.Step(Intent, Dt);
					}
					FBrakeLog Log;
					Log.Add(Bench, Rig, 0.0); // The first response counts too
					const FVector Way = MurimHeroMath::YawQuat(Yaw).GetForwardVector();
					Intent.MoveDir = bTurns ? FMurimVec2{Way.X, Way.Y} : FMurimVec2{};
					for (int32 Frame = 1; Frame <= FMath::RoundToInt32(1.2 / Dt); ++Frame)
					{
						Bench.Step(Intent, Dt);
						Log.Add(Bench, Rig, Frame * Dt);
					}
					const FString What = FString::Printf(TEXT("%s, %.0f fps, %.2f s then %.0f degrees"),
					                                     GGaits[Gait].Name, 1.0 / Dt, RunSec, bTurns ? Yaw : 0.0);
					Log.Check(Test, What, MostKneeDeg[Gait] * FMath::Max(1.0, 60.0 * Dt), !bTurns, Gait);
					Hardest = FMath::Max(Hardest, Log.Hardest);
					Lowest = FMath::Min(Lowest, Log.Lowest);
				}
				Test.AddInfo(FString::Printf(
				    TEXT("%s %s at %.0f fps: knee turns up to %.1f degrees, hips down to %.1f cm"), GGaits[Gait].Name,
				    bTurns ? TEXT("reversals") : TEXT("stops"), 1.0 / Dt, Hardest, Lowest));
			}
		}
	}
}

/** Complete strike-to-strike periods only. A short planned contact can leave a sole sliding on the paving. */
void CheckFlatStrides(FAutomationTestBase& Test, USkeletalMesh* Mesh, const FMurimHeroClipSet& Data)
{
	for (const FGaitRow& Gait : GGaits)
	{
		const FMurimHeroClipFact& Fact = Data.Fact(SteadyClip(Gait, false, true));
		for (const double Dt : GTimeSteps)
		{
			FAssetBench Bench(Mesh);
			FCodeFloor Flat;
			Flat.LengthCm = 4200.0;
			Bench.Build(Flat);
			FMurimHeroIntent Intent;
			Intent.MoveDir = FMurimVec2{1.0, 0.0};
			Intent.bWalk = Gait.bWalk;
			Intent.bSprint = Gait.bSprint;
			int32 First[2] = {INDEX_NONE, INDEX_NONE};
			int32 Since[2] = {};
			int32 Count[2] = {};
			double Duty[2] = {};
			for (int32 Frame = 0; Frame * Dt < 6.0; ++Frame)
			{
				const bool Was[2] = {Bench.Scores[0].bWas, Bench.Scores[1].bWas};
				Bench.Step(Intent, Dt);
				for (int32 Side = 0; Side < 2; ++Side)
				{
					const FScoreLog& Log = Bench.Scores[Side];
					if (Frame * Dt >= 1.2 && !Was[Side] && Log.bWas)
					{
						if (First[Side] == INDEX_NONE)
						{
							First[Side] = Frame;
							Since[Side] = Log.Frames;
						}
						else
						{
							++Count[Side];
							Duty[Side] = double(Log.Frames - Since[Side]) / (Frame - First[Side]);
						}
					}
				}
			}
			for (int32 Side = 0; Side < 2; ++Side)
			{
				const FString What = FString::Printf(TEXT("%s %s at %.0f fps"), Gait.Name,
				                                     Side == 0 ? TEXT("left") : TEXT("right"), 1.0 / Dt);
				Test.AddInfo(FString::Printf(TEXT("%s: scored down %.1f%% over %d strides"), *What, Duty[Side] * 100.0,
				                             Count[Side]));
				Test.TestTrue(What + TEXT(": the score keeps the clip's support"),
				              Count[Side] >= 3 && Duty[Side] >= PlantedShare(Fact, Side) - 0.05);
			}
		}
	}
}

/** Onto the flight from several distances, so that not one phase of the stride decides it. */
void CheckFlightStarts(FAutomationTestBase& Test, USkeletalMesh* Mesh)
{
	FAssetBench Bench(Mesh);
	FCodeFloor Stairs;
	Stairs.TreadCm = 29.5;
	Stairs.RiseCm = 17.9;
	Stairs.LengthCm = 29.5 * 40.0;
	Bench.Build(Stairs);
	for (const FGaitRow& Gait : GGaits)
	{
		for (const double FromCm : {150.0, 234.0})
		{
			Bench.ResetRun();
			Bench.Root.X = -FromCm;
			FMurimHeroIntent Intent;
			for (int32 Frame = 0; Frame < 15; ++Frame)
			{
				Bench.Step(Intent, 1.0 / 60.0);
			}
			Bench.Scores[0] = Bench.Scores[1] = FScoreLog{};
			Intent.MoveDir = FMurimVec2{1.0, 0.0};
			Intent.bSprint = Gait.bSprint;
			Intent.bWalk = Gait.bWalk;
			for (int32 Frame = 0; Frame < (Gait.bWalk ? 170 : 115); ++Frame)
			{
				Bench.Step(Intent, 1.0 / 60.0);
			}
			CheckFloor(Test, Bench.Scores, FString::Printf(TEXT("%s onto the flight from %.0f cm"), Gait.Name, FromCm),
			           nullptr, 0.0);
		}
	}
}
} // namespace

namespace
{
/** All four pieces under her way over the public flight. The city's own coordinates, so a place can be looked up. */
const TCHAR* const GFlightPieces[] = {TEXT("Streets/SM_Stair_ST05b"), TEXT("Streets/SM_Paving_04_09"),
                                      TEXT("Streets/SM_Paving_04_10"), TEXT("Terrain/SM_Terrain_07_10")};

bool HasFlight()
{
	for (const TCHAR* Piece : GFlightPieces)
	{
		if (!FPackageName::DoesPackageExist(FString(TEXT("/Game/Shuangjin/Meshes/")) + Piece))
		{
			return false;
		}
	}
	return true;
}

/** The stair detector can change gait partway through a planted contact. Keep the whole window across that change. */
void CheckProbedFlight(FAutomationTestBase& Test, FAssetBench& Bench, const IMurimHeroFloor& Floor,
                       FFlightProfileCache& Profile, const FFlightRun& Run)
{
	Bench.ResetRun();
	FMurimHeroStairProbe Probe;
	Probe.Configure(Bench.Model.GetConfig());
	Probe.Reset();
	bool bSawStairs = false;
	const auto ReadGround = [&](const FVector& Root, double Way)
	{
		FMurimHeroStairProbe::FQuery Query;
		Query.World = Bench.Scope.World;
		Query.Ignored = Bench.Actor;
		Query.FeetCm = Root;
		Query.Direction = FVector2D(0.0, Way);
		Query.SpeedCmPerSec = Bench.Model.GetMotion().SpeedCmPerSec;
		Query.DeltaSeconds = Run.Dt;
		const FMurimHeroStairReading& Reading = Probe.Probe(Query);
		FMurimHeroGround Ground;
		Ground.bStairs = Reading.bStairs;
		Ground.TreadDepthCm = Reading.TreadDepthCm;
		Ground.RiseCm = Reading.RiseCm;
		bSawStairs |= Ground.bStairs;
		return Ground;
	};
	FSoleLog Logs[2];
	const bool bArrived = WalkPublicFlight(Bench, Floor, Profile, Run, Logs, ReadGround, true);
	const FString What = FString::Printf(TEXT("%s %s with stair probe at %.0f fps"), Run.Gait->Name,
	                                     Run.bUp ? TEXT("up") : TEXT("down"), 1.0 / Run.Dt);
	Test.TestTrue(What + TEXT(": the probe found the flight and she crossed it"), bSawStairs && bArrived);
	CheckScore(Test, Bench.Scores, What);
	CheckFloor(Test, Bench.Scores, What, nullptr, Run.Gait->MinPlanted * 0.6);
}
} // namespace

/**
 * T-ENG-48 on the public flight itself: the stair as it stands in the city, her imported mesh and clips, the traces of
 * the game. An even stair proves little. The one players run on has ragged edges, joints and a trench.
 */
IMPLEMENT_COMPLEX_AUTOMATION_TEST(FMurimHeroAnimRealFlightTest, "Murim.Runtime.HeroAnim.PublicFlight",
                                  GMurimHeroAnimTestFlags)
void FMurimHeroAnimRealFlightTest::GetTests(TArray<FString>& OutBeautifiedNames, TArray<FString>& OutTestCommands) const
{
	const bool bAll = FPackageName::DoesPackageExist(GHeroMeshPath) && HasAnyClip() && HasFlight();
	OutBeautifiedNames.Add(bAll ? TEXT("OnTheRealStair") : TEXT("NOT_PROVEN_assets_not_imported"));
	OutTestCommands.Add(bAll ? TEXT("run") : TEXT("missing"));
}

bool FMurimHeroAnimRealFlightTest::RunTest(const FString& Parameters)
{
	if (Parameters != TEXT("run"))
	{
		AddError(TEXT("Required assets missing (SK_HuaYan, clips, or public flight); cannot verify PublicFlight."));
		return false;
	}
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, GHeroMeshPath);
	if (!TestNotNull(TEXT("SK_HuaYan loads"), Mesh))
	{
		return false;
	}
	// Reuse one world, one compiled flight mesh set, and one loaded AnimInstance across all runs via SnapPose().
	FAssetBench Bench(Mesh);
	if (!CheckClipsOnBench(*this, Bench))
	{
		return false;
	}
	for (const TCHAR* Piece : GFlightPieces)
	{
		if (!TestTrue(FString::Printf(TEXT("%s loads"), Piece), Bench.AddCity(Piece)))
		{
			return false;
		}
	}
	const FMurimHeroWorldFloor Floor(Bench.Scope.World, Bench.Actor, false);
	{
		constexpr int32 Traces = 1000;
		int32 Hits = 0;
		const double From = FPlatformTime::Seconds();
		for (int32 Index = 0; Index < Traces; ++Index)
		{
			FVector Top;
			FVector Ignored;
			const FVector At(GFlightX + Index % 40, GFlightFootY + 1.9 * Index, 1600.0);
			Hits += Floor.FindTop(At, 500.0, 500.0, Top, Ignored) ? 1 : 0;
		}
		const double Ms = (FPlatformTime::Seconds() - From) * 1000.0;
		AddInfo(FString::Printf(TEXT("%d traces on the flight take %.2f ms (%d hits). A frame may need 200"), Traces,
		                        Ms, Hits));
	}
	FFlightProfileCache Profile(Floor);
	const auto MakeBench = [&Bench, &Floor, &Profile](const FFlightRun& Run, FSoleLog(&Logs)[2])
	{
		Bench.ResetRun();
		const auto ReadGround = [&Profile](const FVector& Root, double Way) { return Profile.GroundAt(Root, Way); };
		return WalkPublicFlight(Bench, Floor, Profile, Run, Logs, ReadGround, false);
	};
	CheckPublicFlight(*this, MakeBench);
	CheckWaysOnPublicFlight(*this, MakeBench);
	// Let the detector find the changes itself. Different approaches put them in different parts of the stride.
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[0], true, 65.0, 1.0 / 30.0});
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[0], true, 26.0, 1.0 / 120.0});
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[1], true, 13.0, 1.0 / 120.0});
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[1], false, 39.0, 1.0 / 60.0});
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[2], true, 39.0, 1.0 / 30.0});
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[2], true, 65.0, 1.0 / 30.0});
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[2], false, 13.0, 1.0 / 30.0});
	CheckProbedFlight(*this, Bench, Floor, Profile, FFlightRun{&GGaits[2], false, 39.0, 1.0 / 120.0});
	return true;
}

/**
 * T-ENG-48 on her imported mesh and clips, through the engine: traces, sampling, evaluation, GetFootContact and
 * GetFootReport. Without the assets nothing can be proven. The result then carries NOT_PROVEN in its own name, so a
 * list of passes cannot hide it.
 */
IMPLEMENT_COMPLEX_AUTOMATION_TEST(FMurimHeroAnimAssetsTest, "Murim.Runtime.HeroAnim.ImportedAssets",
                                  GMurimHeroAnimTestFlags)
void FMurimHeroAnimAssetsTest::GetTests(TArray<FString>& OutBeautifiedNames, TArray<FString>& OutTestCommands) const
{
	const bool bMesh = FPackageName::DoesPackageExist(GHeroMeshPath);
	const bool bClips = HasAnyClip();
	OutBeautifiedNames.Add(bMesh && bClips ? TEXT("OnTheRealMesh")
	                       : bMesh         ? TEXT("NOT_PROVEN_clips_not_imported")
	                                       : TEXT("NOT_PROVEN_mesh_not_imported"));
	OutTestCommands.Add(bMesh && bClips ? TEXT("run") : TEXT("missing"));
}

bool FMurimHeroAnimAssetsTest::RunTest(const FString& Parameters)
{
	if (Parameters != TEXT("run"))
	{
		AddError(TEXT("Required assets missing (SK_HuaYan or clips); cannot verify ImportedAssets."));
		return false;
	}
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, GHeroMeshPath);
	if (!TestNotNull(TEXT("SK_HuaYan loads"), Mesh))
	{
		return false;
	}
	{
		FAssetBench ReversalBench(Mesh);
		if (!CheckClipsOnBench(*this, ReversalBench))
		{
			return false; // Whatever she plays instead proves nothing about these clips
		}
		CheckReversals(*this, Mesh, ReversalBench);
	}
	CheckLeanOnMesh(*this, *Mesh);
	CheckHairOnMesh(*this, Mesh);
	CheckFaceLocks(*this, Mesh);
	CheckFlightStarts(*this, Mesh);
	CheckStopsAndReversals(*this, Mesh);
	FMurimHeroClipSet Data;
	if (!TestTrue(TEXT("HeroAnimation.json loads"), Data.LoadFacts()))
	{
		return false;
	}
	CheckFlatStrides(*this, Mesh, Data);
	constexpr double Dt = 1.0 / 60.0;
	FCodeFloor Flat;
	FCodeFloor Ramp;
	Ramp.SlopeRise = 0.2126;
	FCodeFloor Stairs;
	Stairs.TreadCm = 29.5;
	Stairs.RiseCm = 17.9;
	const TPair<const TCHAR*, FCodeFloor*> Grounds[] = {
	    {TEXT("flat"), &Flat}, {TEXT("12 degree ramp"), &Ramp}, {TEXT("public flight"), &Stairs}};
	for (int32 GroundIdx = 0; GroundIdx < UE_ARRAY_COUNT(Grounds); ++GroundIdx)
	{
		const TPair<const TCHAR*, FCodeFloor*>& Ground = Grounds[GroundIdx];
		FAssetBench Bench(Mesh);
		Ground.Value->LengthCm = Ground.Value->TreadCm > 0.0 ? Ground.Value->TreadCm * 60.0 : 3000.0;
		Bench.Build(*Ground.Value);
		if (!TestNotNull(TEXT("The mesh has the hero's anim instance"), Bench.Anim()))
		{
			return false;
		}
		for (int32 GaitIdx = 0; GaitIdx < UE_ARRAY_COUNT(GGaits); ++GaitIdx)
		{
			// Orthogonal 2 gaits per ground (6 runs covering all 3 grounds and all 3 gaits twice on the real mesh).
			if (GaitIdx == (GroundIdx + 1) % UE_ARRAY_COUNT(GGaits))
			{
				continue;
			}
			const FGaitRow& Gait = GGaits[GaitIdx];
			Bench.ResetRun();
			Bench.Root.X = -150.0;
			FMurimHeroIntent Intent;
			for (int32 Frame = 0; Frame < 15; ++Frame)
			{
				Bench.Step(Intent, Dt);
			}
			AddInfo(FString::Printf(TEXT("Standing: %s"), *Bench.Facing.ToText()));
			TestTrue(TEXT("Standing: hips and feet point the way she faces"), Bench.Facing.IsAhead());
			Bench.Facing = FFacingLog{};
			Bench.Frames = 0;
			Bench.Feet[0] = Bench.Feet[1] = FFootLog{};
			Bench.Scores[0] = Bench.Scores[1] = FScoreLog{};
			Intent.MoveDir = FMurimVec2{1.0, 0.0};
			Intent.bSprint = Gait.bSprint;
			Intent.bWalk = Gait.bWalk;
			const int32 ActiveFrames = Gait.bWalk ? 180 : 130;
			for (int32 Frame = 0; Frame < ActiveFrames; ++Frame)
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
			AddInfo(FString::Printf(TEXT("%s: %s"), *What, *Bench.Facing.ToText()));
			TestTrue(What + TEXT(": hips and feet point the way she faces"), Bench.Facing.IsAhead());
			TestTrue(What + TEXT(": a planted foot stays within 3 cm"), Drift <= GMaxDriftCm);
			// From standing straight into a flight, one foot may have to step again at the first riser.
			CheckScore(*this, Bench.Scores, What + TEXT(" over the score"), Ground.Value->TreadCm > 0.0 ? 1 : 0);
			const EMurimHeroClip Clip = SteadyClip(Gait, Ground.Value->TreadCm > 0.0, true);
			// The run up to a flight is level, so there the first strides belong to another clip.
			const FMurimHeroClipFact& Fact = Data.Fact(Clip);
			CheckFloor(*this, Bench.Scores, What + TEXT(" by the floor alone"),
			           Ground.Value->TreadCm > 0.0 ? nullptr : &Fact, PlantedShare(Fact, 0) - 0.1);
			TestEqual(What + TEXT(": both accessors agree in every frame"), Bench.Disagreed, 0);
			TestTrue(What + TEXT(": the feet are planted often enough"), Share >= Gait.MinPlanted * 0.6);
			TestTrue(What + TEXT(": planted soles rest on what is drawn"), Bench.WorstFloatCm < 1.5);
			TestTrue(What + TEXT(": the reported sole is under the real ball joint"),
			         Bench.WorstBallCm < GSoleToBallCm);
		}
	}
	return true;
}

#endif

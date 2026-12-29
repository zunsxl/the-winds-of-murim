#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AttributesRuntime.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Engine/SkeletalMesh.h"
#include "Hero/MurimHeroAnimClips.h"
#include "Hero/MurimHeroAnimCore.h"
#include "Misc/AutomationTest.h"
#include "Misc/PackageName.h"
#include "MurimHeroLocomotionModel.h"
#include "UObject/StrongObjectPtr.h"

/**
 * What her legs do in the moment one movement becomes another, with the clips she really wears. Each test goes through
 * a whole stride, because a stop, a jump or a turn can come at any point of it.
 */
namespace
{
constexpr EAutomationTestFlags GMurimHeroLegsTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr double GMostUnderCm = 1.5;
constexpr double GMostInLeapCm = 5.0; // And where she meets a wall aslant or turns round at it
constexpr double GMostUnderSlopeCm = 2.0;
// At 45 degrees a sprint grazes the ground by 7.2 cm: the arc of the swing is that of a flat stride. The city has no
// such slope.
constexpr double GMostUnderSteepCm = 8.0;
constexpr double GMostInWallCm = 3.0;
constexpr double GWallThickCm = 10.0;
constexpr double GMostDriftCm = 3.0; // AC-005
constexpr double GMostInsideThighCm = 1.0;
constexpr double GNearFloorCm = 1.5;
constexpr double GFloatsCm = 2.5;
constexpr double GMostHangSec = 0.10; // A small hop
constexpr double GLeavesBehindCm = 40.0;
constexpr double GBodyCm = 34.0;        // Her body stops this far from a wall
constexpr double GToesCm = 9.0;         // Of the ball, with the sandal
constexpr double GMostDegAFrame = 62.0; // The solver lets a knee go 57 a frame, which one of 33 ms needs to push off
constexpr double GMostDegAFrameSteady = 52.0;
constexpr double GMostDegAtWall = 45.0; // A frame of 17 ms or less
constexpr double GMostHoldsCmPerSec = 1400.0;
constexpr double GSteps[] = {1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0};

/** The imported mesh and clips, read without a component. */
class FLegsKit
{
public:
	FLegsKit()
	{
		bUsable = Load();
	}
	bool IsUsable() const
	{
		return bUsable;
	}
	const FMurimHeroRig& GetRig() const
	{
		return Rig;
	}
	const FMurimHeroClipSet& GetClips() const
	{
		return Clips;
	}

	void Sample(EMurimHeroClip Clip, double Time01, TArray<FTransform>& OutLocal) const
	{
		const UAnimSequence* Sequence = Sequences[static_cast<int32>(Clip)].Get();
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
		Sequence->GetAnimationPose(Data,
		                           FAnimExtractContext(FMath::Clamp(Time01, 0.0, 1.0) * Sequence->GetPlayLength()));
		for (const FCompactPoseBoneIndex Bone : Pose.ForEachBoneIndex())
		{
			OutLocal[Bones.MakeMeshPoseIndex(Bone).GetInt()] = Pose[Bone];
		}
	}

private:
	bool Load()
	{
		Mesh.Reset(LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/HuaYan/SK_HuaYan")));
		if (!Mesh || !Clips.LoadFacts())
		{
			return false;
		}
		const FReferenceSkeleton& Joints = Mesh->GetRefSkeleton();
		TArray<FName> Names;
		TArray<int32> Parents;
		TArray<FBoneIndexType> All;
		for (int32 Bone = 0; Bone < Joints.GetNum(); ++Bone)
		{
			Names.Add(Joints.GetBoneName(Bone));
			Parents.Add(Joints.GetParentIndex(Bone));
			All.Add(static_cast<FBoneIndexType>(Bone));
		}
		Bones.InitializeTo(All, UE::Anim::FCurveFilterSettings(UE::Anim::ECurveFilterMode::DisallowAll), *Mesh);
		bool bAll = Rig.Build(Names, Parents, Joints.GetRefBonePose());
		for (int32 Index = 0; Index < GMurimHeroClipCount; ++Index)
		{
			const FString Package = TEXT("/Game/Characters/HuaYan/Animations/") + Clips.Facts[Index].Asset;
			UAnimSequence* Sequence =
			    FPackageName::DoesPackageExist(Package)
			        ? LoadObject<UAnimSequence>(nullptr, *(Package + TEXT(".") + Clips.Facts[Index].Asset))
			        : nullptr;
			Sequences[Index].Reset(Sequence);
			Clips.bLoaded[Index] = Sequence != nullptr;
			bAll &= Sequence != nullptr;
		}
		if (bAll)
		{
			Clips.Measure(Rig,
			              [this](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { Sample(Clip, At, Out); });
		}
		return bAll;
	}

	TStrongObjectPtr<USkeletalMesh> Mesh;
	TStrongObjectPtr<UAnimSequence> Sequences[GMurimHeroClipCount];
	FBoneContainer Bones;
	FMurimHeroRig Rig;
	FMurimHeroClipSet Clips;
	bool bUsable = false;
};

/** Level ground, and from the origin on along +X a slope when it has a rise. A wall may stand across it. */
class FLegsFloor final : public IMurimHeroFloor
{
public:
	double Rise = 0.0;
	double WallCm = 1.0e6;
	double PostCm = 1.0e6; // Half its width. As wide as that it is a wall
	double PostAtCm = 0.0; // Its middle along Y
	double BehindCm = 0.0; // How high the ground is behind it
	double PlankCm = -1.0e6; // Centre of a raised board, ten centimetres wide
	double HeightAt(double X) const
	{
		if (FMath::Abs(X - PlankCm) <= 5.0)
		{
			return 2.4;
		}
		return X > WallCm ? BehindCm : FMath::Max(0.0, X) * Rise;
	}
	virtual bool FindTop(const FVector& AtCm, double UpCm, double DownCm, FVector& OutCm,
	                     FVector& OutNormal) const override
	{
		OutCm = FVector(AtCm.X, AtCm.Y, HeightAt(AtCm.X));
		OutNormal = AtCm.X > 0.0 ? FVector(-Rise, 0.0, 1.0).GetSafeNormal() : FVector::UpVector;
		return OutCm.Z <= AtCm.Z + UpCm && OutCm.Z >= AtCm.Z - DownCm;
	}
	/** Her body slides along it, and round it where it is a post. */
	FVector KeepBodyOut(const FVector& AtCm) const
	{
		const FVector NearestCm(FMath::Clamp(AtCm.X, WallCm, WallCm + GWallThickCm),
		                        FMath::Clamp(AtCm.Y, PostAtCm - PostCm, PostAtCm + PostCm), AtCm.Z);
		const FVector Off = AtCm - NearestCm;
		return Off.Size() < GBodyCm ? NearestCm + Off.GetSafeNormal() * GBodyCm : AtCm;
	}
	/** Like the game: a ball that meets the wall with its side, and then goes on by its radius. */
	virtual double ClearLength(const FVector& FromCm, const FVector& ToCm, double RadiusCm) const override
	{
		const double Far = FVector::Dist(FromCm, ToCm);
		// From behind it a look back would meet its other side.
		const double FrontCm = WallCm - RadiusCm;
		const double BackCm = WallCm + GWallThickCm + RadiusCm;
		const double Side = FromCm.X > BackCm && ToCm.X < BackCm ? BackCm : FrontCm;
		const bool bCrosses = (FromCm.X > BackCm && ToCm.X < BackCm) || (FromCm.X <= FrontCm && ToCm.X > FrontCm);
		const double Share = bCrosses ? (Side - FromCm.X) / (ToCm.X - FromCm.X) : 1.0;
		const bool bMeets = FMath::Abs(FMath::Lerp(FromCm.Y, ToCm.Y, Share) - PostAtCm) < PostCm + RadiusCm;
		for (double At = 0.0; Rise > 0.0 && At < Far; At += 1.0)
		{
			const FVector Here = FMath::Lerp(FromCm, ToCm, At / Far);
			if (Here.Z < HeightAt(Here.X) + RadiusCm)
			{
				return FMath::Min(Far, At + RadiusCm);
			}
		}
		return bCrosses && bMeets ? FMath::Min(Far, Far * Share + RadiusCm) : Far;
	}
};

/** How a leg joint moves: the angle between where it is and where its last step was taking it. */
struct FPop
{
	double Deg = 0.0;
	FName Bone;
	double AtSec = 0.0;
	int32 Frame = 0;
};

class FLegsBench
{
public:
	explicit FLegsBench(const FLegsKit& InKit, double InDt) : Kit(InKit), Rig(InKit.GetRig()), Model(Config), Dt(InDt)
	{
		Core.Prepare(Rig, [](EMurimHeroClip, double, TArray<FTransform>&) {});
		Core.Clips = Kit.GetClips();
		Model.Reset(0.0);
		for (const FMurimHeroLeg& Leg : Rig.Legs)
		{
			for (const int32 Bone : {Leg.Thigh, Leg.Calf, Leg.Foot, Leg.Ball})
			{
				Joints.Add(Bone);
			}
		}
	}

	void Go(double YawDeg, EMurimHeroGait Gait)
	{
		const FVector Way = MurimHeroMath::YawQuat(YawDeg).GetForwardVector();
		Intent.MoveDir = FMurimVec2{Way.X, Way.Y};
		Intent.bSprint = Gait == EMurimHeroGait::Sprint;
		Intent.bWalk = Gait == EMurimHeroGait::Walk;
	}
	void Halt()
	{
		Intent.MoveDir = FMurimVec2{};
	}
	void Jump()
	{
		Intent.bJumpPressed = true;
	}

	void Step()
	{
		FMurimHeroGround Ground;
		Ground.bGrounded = Height <= 1.0e-6;
		if (TreadCm > 0.0 && Root.X > 0.0)
		{
			Ground.bStairs = Ground.bGrounded;
			Ground.TreadDepthCm = TreadCm;
			Ground.RiseCm = TreadCm * Floor.Rise;
		}
		const double PreviousUp = Model.GetMotion().VerticalCmPerSec;
		const FMurimHeroMotion& Motion = Model.Step(Dt, Intent, Ground);
		Intent.bJumpPressed = false;
		FMurimVec2 Moved = Model.GetStepVelocity();
		const FVector Wanted = Root + FVector(Moved.X * Dt, Moved.Y * Dt, 0.0);
		const FVector Kept = Floor.KeepBodyOut(Wanted);
		Moved = Kept == Wanted ? Moved : FMurimVec2{(Kept.X - Root.X) / Dt, (Kept.Y - Root.Y) / Dt};
		Root = Kept;
		const double FromUp = Motion.bJumpStarted ? Model.GetJumpSpeedCmPerSec() : PreviousUp;
		Height = Motion.bGrounded ? 0.0 : FMath::Max(0.0, Height + 0.5 * (FromUp + Motion.VerticalCmPerSec) * Dt);
		Root.Z = Floor.HeightAt(Root.X) + Height;
		Model.CommitResolved(Moved, Motion.VerticalCmPerSec, Dt);
		if (Height <= 1.0e-6)
		{
			Model.CommitLanding();
		}
		FMurimHeroFrame Frame;
		Frame.Motion = Model.GetMotion();
		Frame.ComponentToWorld =
		    FTransform(MurimHeroMath::YawQuat(Frame.Motion.FacingYawDeg - Rig.ForwardYawDeg), Root);
		Frame.Dt = Dt;
		Core.Update(Frame, Floor);
		Core.Evaluate([this](EMurimHeroClip Clip, double At, TArray<FTransform>& Out) { Kit.Sample(Clip, At, Out); });
		ClockSec += Dt;
		Measure();
	}

	void Run(double Seconds)
	{
		for (int32 Frame = FMath::RoundToInt32(Seconds / Dt); Frame > 0; --Frame)
		{
			Step();
		}
	}

	/** From here on the log counts. What the joints were doing before still says where they were going. */
	void Watch()
	{
		Worst = FPop{};
		WorstDriftCm = WorstFloatCm = WorstAsideCm = 0.0;
		HangSec = WorstHangSec = 0.0;
		HandRoomCm = 1.0e3;
		ElbowDeg = 0.0;
		InWallCm = FaceInWallCm = HandInWallCm = KneeInWallCm = -1.0e3;
		UnderFloorCm = HeldUpCm = MostHeldBackCm = HoldsCmPerSec = 0.0;
		WatchedFrom = ClockSec;
		for (FFoot& Foot : Feet)
		{
			Foot.bDown = Foot.bWanted = false;
		}
	}

	bool IsOnGround() const
	{
		return Height <= 1.0e-6;
	}

	/** The way her face points in the world. */
	double LooksDeg() const
	{
		const FQuat Turn =
		    Core.GetPoser().GetComponent()[Rig.Head].GetRotation() * Rig.RefComponent[Rig.Head].GetRotation().Inverse();
		const FVector Way = Turn.RotateVector(MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetForwardVector());
		return Model.GetMotion().FacingYawDeg + MurimHeroMath::YawOf(Way) - Rig.ForwardYawDeg;
	}

	const FLegsKit& Kit;
	const FMurimHeroRig& Rig;
	FMurimHeroMovementConfig Config;
	FMurimHeroLocomotionModel Model;
	FMurimHeroIntent Intent;
	FMurimHeroAnimCore Core;
	FLegsFloor Floor;
	FVector Root = FVector::ZeroVector;
	double Height = 0.0;
	double TreadCm = 0.0; // Of a flight on the slope, whose edges the floor leaves out
	double Dt;
	double ClockSec = 0.0;
	double WatchedFrom = 0.0;
	FPop Worst;
	TArray<FString> Seen;      // Every frame of it
	double WorstDriftCm = 0.0; // Of a foot that is wanted down and lies on the ground
	double WorstFloatCm = 0.0; // Of a foot that is wanted down, past the frame of its strike
	int32 DriftFrame = 0;
	int32 FloatFrame = 0;
	int32 AsideFrame = 0;
	double WorstHangSec = 0.0; // With neither foot on the ground, no faster than a walk
	double HangSec = 0.0;
	double WorstAsideCm = 0.0;   // Of a foot in the air ahead of her, from the line she goes on
	double StrikesAheadCm = 0.0; // Of her, where the last foot came down
	double HandRoomCm = 1.0e3;   // The least between a hand and the skin of a thigh, or below zero how deep it is in it
	int32 HandFrame = 0;
	double ElbowDeg = 0.0;    // The most that either is folded
	double InWallCm = -1.0e3; // How far the toes were past the wall at the worst
	int32 InWallFrame = 0;
	double UnderFloorCm = 0.0;
	double HeldUpCm = 0.0;       // Of a foot that stands, over the ground on her side of the wall
	double MostHeldBackCm = 0.0; // Of a swinging foot
	double HoldsCmPerSec = 0.0;  // The fastest that grew
	double FaceInWallCm = -1.0e3;
	double HandInWallCm = -1.0e3;
	double KneeInWallCm = -1.0e3;

private:
	struct FFoot
	{
		FVector FromCm = FVector::ZeroVector;
		bool bDown = false;
		bool bWanted = false;
		bool bHadTwo = false;
		double WasUpCm = 0.0;
		double DriftedCm = 0.0;
		double HeldBackCm = 0.0;
	};

	void Measure()
	{
		const TArray<FTransform>& Local = Core.GetPoser().GetLocal();
		TArray<FQuat> Now;
		TArray<FQuat> Turned;
		double Pops[8] = {};
		for (int32 Index = 0; Index < Joints.Num(); ++Index)
		{
			Now.Add(Local[Joints[Index]].GetRotation());
			if (Last.Num() == Joints.Num())
			{
				Turned.Add(Now[Index] * Last[Index].Inverse());
				Turned.Last().EnforceShortestArcWith(FQuat::Identity);
			}
			if (Turned.Num() == Index + 1 && LastTurned.Num() == Joints.Num())
			{
				const FVector Off = Turned[Index].ToRotationVector() - LastTurned[Index].ToRotationVector();
				const double Deg = FMath::RadiansToDegrees(Off.Size());
				if (Deg > Worst.Deg)
				{
					Worst = FPop{Deg, Rig.Names[Joints[Index]], ClockSec - WatchedFrom, Seen.Num()};
				}
				Pops[Index] = Deg;
			}
		}
		Last = MoveTemp(Now);
		LastTurned = MoveTemp(Turned);
		Seen.Add(Describe(Pops));
		MeasureHands();
		MeasureAtWall();
		const FVector Ahead = MurimHeroMath::YawQuat(Model.GetMotion().FacingYawDeg).GetForwardVector();
		const double LowerCm = FMath::Min(Core.ReportFoot(0).SoleCm.Z, Core.ReportFoot(1).SoleCm.Z) - Root.Z;
		const bool bHangs = IsOnGround() && Model.GetMotion().SpeedCmPerSec < 150.0 && LowerCm > GFloatsCm;
		HangSec = bHangs ? HangSec + Dt : 0.0;
		WorstHangSec = FMath::Max(WorstHangSec, HangSec);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroFootReport Report = Core.ReportFoot(Side);
			FFoot& Foot = Feet[Side];
			const FMurimHeroPrint& Print = Core.GetResult().Prints[Side];
			const double Toes = GToesCm * FMath::Cos(FMath::DegreesToRadians(Print.PitchDeg)) *
			                    FMath::Cos(FMath::DegreesToRadians(Print.YawDeg));
			InWallFrame = Report.SoleCm.X + Toes - Floor.WallCm > InWallCm ? Seen.Num() - 1 : InWallFrame;
			InWallCm = FMath::Max(InWallCm, Report.SoleCm.X + Toes - Floor.WallCm);
			const double Up = Report.SoleCm.Z - Floor.HeightAt(FMath::Min(Report.SoleCm.X, Floor.WallCm));
			const double HeldBack = Core.GetInput().Goals[Side].HeldBackCm.Size();
			HoldsCmPerSec = FMath::Max(HoldsCmPerSec, (HeldBack - Foot.HeldBackCm) / Dt);
			MostHeldBackCm = FMath::Max(MostHeldBackCm, HeldBack);
			Foot.HeldBackCm = HeldBack;
			HeldUpCm = Report.bHeld && IsOnGround() ? FMath::Max(HeldUpCm, Up) : HeldUpCm;
			UnderFloorCm = IsOnGround() ? FMath::Max(UnderFloorCm, -Up) : UnderFloorCm;
			const bool bWanted = Report.bScorePlanted && IsOnGround();
			// One that had to leave early behind her is on its next step already.
			const bool bLeft = !Report.bHeld && FVector::DotProduct(Report.SoleCm - Root, Ahead) < -GLeavesBehindCm;
			if (bWanted && Foot.bWanted && Foot.bHadTwo && !bLeft)
			{
				FloatFrame = Foot.WasUpCm > WorstFloatCm ? Seen.Num() - 2 : FloatFrame;
				WorstFloatCm = FMath::Max(WorstFloatCm, FMath::Min(Foot.WasUpCm, 1.0e3));
			}
			Foot.bHadTwo = bWanted && Foot.bWanted;
			Foot.WasUpCm = Up;
			Foot.bWanted = bWanted;
			const bool bDown = bWanted && Up < GNearFloorCm;
			const FVector Off = MurimHeroMath::YawQuat(-Model.GetMotion().FacingYawDeg)
			                        .RotateVector(Core.GetResult().Prints[Side].BallCm - Root);
			const double Aside = bDown || !IsOnGround() || Off.X < 0.0 ? 0.0 : FMath::Abs(Off.Y);
			AsideFrame = Aside > WorstAsideCm ? Seen.Num() - 1 : AsideFrame;
			WorstAsideCm = FMath::Max(WorstAsideCm, Aside);
			StrikesAheadCm = bDown && !Foot.bDown ? Off.X : StrikesAheadCm;
			Foot.FromCm = Foot.bDown ? Foot.FromCm : Report.SoleCm;
			const double Drift = bDown ? FVector::Dist(Foot.FromCm, Report.SoleCm) : 0.0;
			// Where it begins to slide says more than where it has slid furthest
			const bool bBegins = Drift > GMostDriftCm && Foot.DriftedCm <= GMostDriftCm && Drift > WorstDriftCm;
			DriftFrame = bBegins ? Seen.Num() - 1 : DriftFrame;
			Foot.DriftedCm = Drift;
			WorstDriftCm = FMath::Max(WorstDriftCm, Drift);
			Foot.bDown = bDown;
		}
	}

	/** Her face is 12 cm ahead of the head joint, a kneecap 6.6 of the knee and a fingertip 2 of the last joint. */
	void MeasureAtWall()
	{
		const TArray<FTransform>& Pose = Core.GetPoser().GetComponent();
		const FQuat Turn = MurimHeroMath::YawQuat(Model.GetMotion().FacingYawDeg - Rig.ForwardYawDeg);
		const auto InWall = [&](int32 Bone, double MoreCm)
		{ return Root.X + Turn.RotateVector(Pose[Bone].GetLocation()).X + MoreCm - Floor.WallCm; };
		FaceInWallCm = FMath::Max(FaceInWallCm, InWall(Rig.Head, 12.0));
		for (const FMurimHeroLeg& Leg : Rig.Legs)
		{
			KneeInWallCm = FMath::Max(KneeInWallCm, InWall(Leg.Calf, 6.6));
		}
		for (const TCHAR* const Joint : {TEXT("middle_03_l"), TEXT("middle_03_r"), TEXT("hand_l"), TEXT("hand_r")})
		{
			HandInWallCm = FMath::Max(HandInWallCm, InWall(Rig.Find(Joint), 2.0));
		}
	}

	/** Her thigh is some 8 cm thick at the hip and 6 at the knee, and a joint of a finger lies 1 cm under its skin. */
	void MeasureHands()
	{
		const TArray<FTransform>& Pose = Core.GetPoser().GetComponent();
		for (const TCHAR* const Joint : {TEXT("hand"), TEXT("thumb_03"), TEXT("index_01"), TEXT("index_03"),
		                                 TEXT("middle_03"), TEXT("pinky_01"), TEXT("pinky_03")})
		{
			for (int32 Which = 0; Which < 4; ++Which)
			{
				const FMurimHeroLeg& Leg = Rig.Legs[Which / 2];
				const int32 Bone =
				    Rig.Find(*FString::Printf(TEXT("%s_%s"), Joint, Which % 2 == 0 ? TEXT("l") : TEXT("r")));
				// The tip of a finger is almost another link further on than its last joint.
				const FVector Joint3 = Pose[Bone].GetLocation();
				const bool bTip = FString(Joint).EndsWith(TEXT("_03"));
				const FVector At =
				    bTip ? Joint3 + (Joint3 - Pose[Rig.Parents[Bone]].GetLocation()) * 0.9 : FVector(Joint3);
				const FVector Hip = Pose[Leg.Thigh].GetLocation();
				const FVector Along = Pose[Leg.Calf].GetLocation() - Hip;
				const double Down = FMath::Clamp(FVector::DotProduct(At - Hip, Along) / Along.SizeSquared(), 0.0, 1.0);
				const double Room = FVector::Dist(At, Hip + Along * Down) - FMath::Lerp(8.0, 6.0, Down) - 1.0;
				HandFrame = Room < HandRoomCm ? Seen.Num() - 1 : HandFrame;
				HandRoomCm = FMath::Min(HandRoomCm, Room);
			}
		}
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FVector Elbow = Pose[Rig.LowerArms[Side]].GetLocation();
			const FVector Hand = Pose[Rig.Find(Side == 0 ? TEXT("hand_l") : TEXT("hand_r"))].GetLocation();
			const FVector Upper = (Elbow - Pose[Rig.UpperArms[Side]].GetLocation()).GetSafeNormal();
			const double Straight = FVector::DotProduct(Upper, (Hand - Elbow).GetSafeNormal());
			ElbowDeg = FMath::Max(ElbowDeg, FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Straight, -1.0, 1.0))));
		}
	}

	/** One line about both legs, for whoever has to find out what went wrong. */
	FString Describe(const double (&Pops)[8]) const
	{
		const FMurimHeroMotion& Motion = Model.GetMotion();
		const TArray<FTransform>& Pose = Core.GetPoser().GetComponent();
		FString Line =
		    FString::Printf(TEXT("%6.3f %s %3.0f cm/s, turned %4.0f, stride %.2f"), ClockSec - WatchedFrom,
		                    PhaseName(Motion.Phase), Motion.SpeedCmPerSec, Motion.FacingYawDeg, Motion.Stride01);
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroLeg& Leg = Rig.Legs[Side];
			const FMurimHeroFootReport Foot = Core.ReportFoot(Side);
			const FMurimHeroPrint& Print = Core.GetResult().Prints[Side];
			const FVector Off = MurimHeroMath::YawQuat(-Motion.FacingYawDeg).RotateVector(Print.BallCm - Root);
			const FVector Thigh = Pose[Leg.Calf].GetLocation() - Pose[Leg.Thigh].GetLocation();
			const FVector Shin = Pose[Leg.Foot].GetLocation() - Pose[Leg.Calf].GetLocation();
			const double Knee =
			    FMath::RadiansToDegrees(FMath::Acos(FVector::DotProduct(Thigh.GetSafeNormal(), Shin.GetSafeNormal())));
			Line += FString::Printf(
			    TEXT(" | %s%s ahead %4.0f aside %4.0f up %4.1f knee %3.0f heel %4.0f pops %3.0f %3.0f %3.0f %3.0f"),
			    Foot.bScorePlanted ? TEXT("P") : TEXT("-"), Foot.bHeld ? TEXT("H") : TEXT("-"), Off.X, Off.Y,
			    Foot.SoleCm.Z - Floor.HeightAt(Foot.SoleCm.X), Knee, Print.PitchDeg, Pops[Side * 4], Pops[Side * 4 + 1],
			    Pops[Side * 4 + 2], Pops[Side * 4 + 3]);
		}
		return Line;
	}

	static const TCHAR* PhaseName(EMurimHeroPhase Phase)
	{
		switch (Phase)
		{
		case EMurimHeroPhase::Start:
			return TEXT("start ");
		case EMurimHeroPhase::Steady:
			return TEXT("steady");
		case EMurimHeroPhase::Stop:
			return TEXT("stop  ");
		case EMurimHeroPhase::Pivot:
			return TEXT("pivot ");
		case EMurimHeroPhase::Rise:
			return TEXT("rise  ");
		case EMurimHeroPhase::Fall:
			return TEXT("fall  ");
		case EMurimHeroPhase::Land:
			return TEXT("land  ");
		default:
			return TEXT("idle  ");
		}
	}

	TArray<int32> Joints;
	TArray<FQuat> Last;
	TArray<FQuat> LastTurned;
	FFoot Feet[2];
};

/**
 * An angle a frame at 60 Hz, for any frame rate. A sudden change of speed shows as such, whatever the frame lasts.
 * Whatever a long frame would allow, more than `Most` in a single one is a jump to the eye.
 */
double AtRate(double DegAt60, double Dt, double Most)
{
	const double Deg = DegAt60 * FMath::Pow(Dt * 60.0, Dt * 60.0 > 1.0 ? 1.2 : 1.0); // A strike takes one frame
	return FMath::Min(Deg, Most);
}

const TCHAR* GaitName(EMurimHeroGait Gait)
{
	return Gait == EMurimHeroGait::Sprint ? TEXT("sprint") : Gait == EMurimHeroGait::Jog ? TEXT("jog") : TEXT("walk");
}

/** Keeps the worst of a whole stride of tries and says which one it was. */
struct FWorstTry
{
	FPop Pop;
	FString Around[3];
	double DriftCm = 0.0;
	double FloatCm = 0.0;
	int32 PopTry = 0;
	int32 DriftTry = 0;
	int32 FloatTry = 0;

	static FString Near(const FLegsBench& Bench, int32 Middle)
	{
		FString Lines;
		for (int32 Frame = Middle - 5; Frame <= Middle + 4; ++Frame)
		{
			Lines += Bench.Seen.IsValidIndex(Frame) ? TEXT("\n") + Bench.Seen[Frame] : FString();
		}
		return Lines;
	}

	void Add(const FLegsBench& Bench, int32 Try)
	{
		if (Bench.Worst.Deg > Pop.Deg)
		{
			Around[0] = Near(Bench, Bench.Worst.Frame);
		}
		PopTry = Bench.Worst.Deg > Pop.Deg ? Try : PopTry;
		Pop = Bench.Worst.Deg > Pop.Deg ? Bench.Worst : Pop;
		Around[1] = Bench.WorstDriftCm > DriftCm ? Near(Bench, Bench.DriftFrame) : Around[1];
		Around[2] = Bench.WorstFloatCm > FloatCm ? Near(Bench, Bench.FloatFrame) : Around[2];
		DriftTry = Bench.WorstDriftCm > DriftCm ? Try : DriftTry;
		DriftCm = FMath::Max(DriftCm, Bench.WorstDriftCm);
		FloatTry = Bench.WorstFloatCm > FloatCm ? Try : FloatTry;
		FloatCm = FMath::Max(FloatCm, Bench.WorstFloatCm);
	}

	void Check(FAutomationTestBase& Test, const FString& What, double MostDeg) const
	{
		const FString Said = FString::Printf(TEXT("%s: %s jumps %.1f degrees at %.3f s (try %d, most %.1f), a sole "
		                                          "slides %.1f cm (try %d) and floats %.1f cm (try %d)"),
		                                     *What, *Pop.Bone.ToString(), Pop.Deg, Pop.AtSec, PopTry, MostDeg, DriftCm,
		                                     DriftTry, FloatCm, FloatTry);
		Test.AddInfo(Said);
		if (Pop.Deg > MostDeg || DriftCm > GMostDriftCm || FloatCm > GFloatsCm)
		{
			Test.AddError(Said + (Pop.Deg > MostDeg ? Around[0] : FString()) +
			              (DriftCm > GMostDriftCm ? TEXT("\nThe slide:") + Around[1] : FString()) +
			              (FloatCm > GFloatsCm ? TEXT("\nThe float:") + Around[2] : FString()));
		}
	}
};

constexpr int32 GTries = 16; // Through one stride

double StrideSec(EMurimHeroGait Gait)
{
	return 2.0 / (Gait == EMurimHeroGait::Sprint ? 3.75 : Gait == EMurimHeroGait::Jog ? 3.3 : 1.9);
}

/** She goes straight for a while and a part of a stride. Then something happens. */
template <class TThen>
void ThroughAStride(FAutomationTestBase& Test, const FLegsKit& Kit, EMurimHeroGait Gait, double Dt, const FString& What,
                    double MostDeg, const TThen& Then)
{
	FWorstTry All;
	for (int32 Try = 0; Try < GTries; ++Try)
	{
		FLegsBench Bench(Kit, Dt);
		Bench.Run(0.3);
		Bench.Go(0.0, Gait);
		Bench.Run(2.2 + StrideSec(Gait) * Try / GTries);
		Bench.Watch();
		Then(Bench);
		All.Add(Bench, Try);
	}
	All.Check(Test, FString::Printf(TEXT("%s from a %s at %.0f Hz"), *What, GaitName(Gait), 1.0 / Dt),
	          AtRate(MostDeg, Dt, GMostDegAFrame));
}

TUniquePtr<FLegsKit> KitFor(FAutomationTestBase& Test)
{
	TUniquePtr<FLegsKit> Kit = MakeUnique<FLegsKit>();
	return Test.TestTrue(TEXT("Her mesh and every one of her clips are there"), Kit->IsUsable()) ? MoveTemp(Kit)
	                                                                                             : nullptr;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsStopTest, "Murim.Runtime.HeroLegs.StopsWithoutAKick",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsStopTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		// A foot that is 5 cm up stands on the next frame at any rate, so half a frame does not have half of that.
		const double Walks = Dt * 60.0 < 1.0 ? 50.0 : 36.0;
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			if (Kit)
			{
				ThroughAStride(*this, *Kit, Gait, Dt, TEXT("A stop"), Gait == EMurimHeroGait::Walk ? Walks : 40.0,
				               [](FLegsBench& Bench)
				               {
					               Bench.Halt();
					               Bench.Run(0.8);
				               });
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsHangTest, "Murim.Runtime.HeroLegs.ComesDownWhenSheLetsGo",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsHangTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const double Turn : {0.0, 73.0, -90.0, 180.0})
			{
				double MostSec = 0.0;
				FString Case;
				for (int32 Try = 0; Kit && Try < 96; ++Try)
				{
					// The key is let go for a moment, then pressed another way, and let go again within a step.
					FLegsBench Bench(*Kit, Dt);
					Bench.Run(0.3);
					Bench.Go(0.0, Gait);
					Bench.Run(1.0 + StrideSec(Gait) * (Try % 4) / 4);
					Bench.Halt();
					Bench.Run(0.08 + 0.08 * (Try / 4 % 4));
					Bench.Watch();
					Bench.Go(Turn, Gait);
					Bench.Run(0.05 + 0.05 * (Try / 16));
					Bench.Halt();
					Bench.Run(0.7);
					Case = Bench.WorstHangSec > MostSec ? FString::Printf(TEXT("try %d"), Try) : Case;
					MostSec = FMath::Max(MostSec, Bench.WorstHangSec);
				}
				const FString Said = FString::Printf(
				    TEXT("Neither foot is down for %.3f s after a turn of %.0f from a %s at %.0f Hz (%s)"), MostSec,
				    Turn, GaitName(Gait), 1.0 / Dt, *Case);
				AddInfo(Said);
				TestTrue(Said, MostSec <= GMostHangSec + Dt);
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsGaitTest, "Murim.Runtime.HeroLegs.SlowsDownInTheAir",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsGaitTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (const double Turn : {0.0, 90.0})
		{
			if (Kit)
			{
				ThroughAStride(*this, *Kit, EMurimHeroGait::Sprint, Dt,
				               FString::Printf(TEXT("A walk %.0f degrees aside"), Turn), 40.0,
				               [Turn](FLegsBench& Bench)
				               {
					               Bench.Go(Turn, EMurimHeroGait::Walk);
					               Bench.Run(1.0);
				               });
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsLandTest, "Murim.Runtime.HeroLegs.LandsWhereItComesDown",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsLandTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			if (Kit)
			{
				ThroughAStride(*this, *Kit, Gait, Dt, TEXT("A jump"), 40.0,
				               [](FLegsBench& Bench)
				               {
					               Bench.Jump();
					               Bench.Run(1.6);
				               });
				ThroughAStride(*this, *Kit, Gait, Dt, TEXT("A jump and a turn in the air"), 40.0,
				               [Gait](FLegsBench& Bench)
				               {
					               Bench.Jump();
					               Bench.Run(0.2);
					               Bench.Go(120.0, Gait);
					               Bench.Run(1.0);
				               });
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsTurnBackTest, "Murim.Runtime.HeroLegs.TurnsBackOnTheRightFoot",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsTurnBackTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const double Turn : {135.0, -135.0, 180.0})
			{
				if (Kit)
				{
					ThroughAStride(*this, *Kit, Gait, Dt, FString::Printf(TEXT("A turn by %.0f degrees"), Turn), 40.0,
					               [Turn, Gait](FLegsBench& Bench)
					               {
						               Bench.Go(Turn, Gait);
						               Bench.Run(1.3);
					               });
				}
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsCornerTest, "Murim.Runtime.HeroLegs.SwingsRoundACorner",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsCornerTest::RunTest(const FString&)
{
	constexpr double SameStepCm = 6.0;
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			// A jog has hardly begun its swing when she is round already
			// At 30 Hz she comes round by up to 20 degrees between two frames, and the foot is seen further out.
			const bool bSlowFrames = Dt > 0.02;
			const double MostAsideCm =
			    Gait == EMurimHeroGait::Sprint ? (bSlowFrames ? 41.5 : 37.0) : (bSlowFrames ? 43.5 : 42.0);
			for (const double Turn : {90.0, -90.0})
			{
				if (!Kit)
				{
					continue;
				}
				const FString What = FString::Printf(TEXT("A corner of %.0f degrees"), Turn);
				double Aside = 0.0;
				FString Wide;
				double Off = 0.0;
				ThroughAStride(*this, *Kit, Gait, Dt, What, 40.0,
				               [&](FLegsBench& Bench)
				               {
					               const double Straight = Bench.StrikesAheadCm;
					               Bench.Go(Turn, Gait);
					               Bench.Run(0.3 + 2.0 * StrideSec(Gait)); // The turn, and two strides
					               Wide = Bench.WorstAsideCm > Aside ? FWorstTry::Near(Bench, Bench.AsideFrame) : Wide;
					               Aside = FMath::Max(Aside, Bench.WorstAsideCm);
					               Off = FMath::Max(Off, FMath::Abs(Bench.StrikesAheadCm - Straight));
				               });
				const FString Said = FString::Printf(TEXT("%s from a %s at %.0f Hz: a foot swings %.1f cm wide and two "
				                                          "strides later comes down %.1f cm off its place"),
				                                     *What, GaitName(Gait), 1.0 / Dt, Aside, Off);
				AddInfo(Said);
				if (Aside > MostAsideCm || Off > SameStepCm)
				{
					AddError(Said + Wide);
				}
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsAgainTest, "Murim.Runtime.HeroLegs.SetsOffWithAFootInTheAir",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsAgainTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (const double Turn : {0.0, 180.0})
		{
			for (const double Rest : {0.1, 0.3})
			{
				if (Kit)
				{
					ThroughAStride(
					    *this, *Kit, EMurimHeroGait::Jog, Dt,
					    FString::Printf(TEXT("%.1f s of a stop and off again %.0f degrees aside"), Rest, Turn), 40.0,
					    [Turn, Rest](FLegsBench& Bench)
					    {
						    Bench.Halt();
						    Bench.Run(Rest);
						    Bench.Go(Turn, EMurimHeroGait::Jog);
						    Bench.Run(1.0);
					    });
				}
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsToesTest, "Murim.Runtime.HeroLegs.ToesStraightenOut",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsToesTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			if (Kit)
			{
				FLegsBench Bench(*Kit, Dt);
				Bench.Go(0.0, Gait);
				Bench.Run(2.5);
				Bench.Watch();
				Bench.Run(2.0);
				FWorstTry All;
				All.Add(Bench, 0);
				All.Check(*this, FString::Printf(TEXT("A steady %s at %.0f Hz"), GaitName(Gait), 1.0 / Dt),
				          AtRate(25.0, Dt, GMostDegAFrameSteady));
			}
		}
	}
	return true;
}

/** Her head goes first into a turn. It gets there once and stays, and does not run on with her hips and come back. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsLooksTest, "Murim.Runtime.HeroLegs.LooksWhereSheGoes",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsLooksTest::RunTest(const FString&)
{
	constexpr double ThereDeg = 8.0;
	constexpr double MostOffDeg = 12.0; // At a run it sways a few degrees with every stride
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (int32 Case = 0; Kit && Case < 9; ++Case)
		{
			const EMurimHeroGait Gait =
			    static_cast<EMurimHeroGait>(static_cast<int32>(EMurimHeroGait::Walk) + Case % 3);
			const double Turn = Case < 3 ? 175.0 : Case < 6 ? -175.0 : 90.0;
			double Most = 0.0;
			for (int32 Try = 0; Try <= GTries; ++Try)
			{
				FLegsBench Bench(*Kit, Dt);
				Bench.Go(0.0, Gait);
				Bench.Run(Try == GTries ? 2.0 * Dt : 2.2 + StrideSec(Gait) * Try / GTries); // The last from rest
				Bench.Go(Turn, Gait);
				bool bThere = false;
				for (double Sec = 0.0; Sec < 1.2; Sec += Dt)
				{
					Bench.Step();
					const double Off = FMath::Abs(FRotator::NormalizeAxis(Bench.LooksDeg() - Turn));
					bThere |= Off < ThereDeg;
					Most = bThere ? FMath::Max(Most, Off) : Most;
				}
				TestTrue(TEXT("She looks the new way in the end"), bThere);
			}
			const FString Said =
			    FString::Printf(TEXT("A turn by %.0f degrees from a %s at %.0f Hz: once there she looks "
			                         "up to %.1f degrees off"),
			                    Turn, GaitName(Gait), 1.0 / Dt, Most);
			AddInfo(Said);
			TestTrue(Said, Most <= MostOffDeg);
		}
	}
	return true;
}

/** Another wish in the middle of a turn, less far round than she looks already. Her head comes over and does not snap.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsMindTest, "Murim.Runtime.HeroLegs.ChangesHerMind",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsMindTest::RunTest(const FString&)
{
	// Gained or lost from one frame to the next. She stops looking further round within two or three frames of 60 Hz.
	constexpr double MostDegPerSec = 760.0;
	constexpr double MostDegPerSecAt30 = 1050.0;
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		for (int32 Case = 0; Kit && Case < 6; ++Case)
		{
			const EMurimHeroGait Gait =
			    static_cast<EMurimHeroGait>(static_cast<int32>(EMurimHeroGait::Walk) + Case % 3);
			const double Second = Case < 3 ? 40.0 : -60.0;
			double Most = 0.0;
			double MostAfter = 0.0;
			for (const double AfterSec : {0.05, 0.1, 0.15, 0.2, 0.3, 0.4})
			{
				FLegsBench Bench(*Kit, Dt);
				Bench.Go(0.0, Gait);
				Bench.Run(2.2);
				Bench.Go(110.0, Gait);
				Bench.Run(AfterSec);
				// Her hips turn over to the other side at once. Her head may go with them or stay on the street, and
				// only a jump against both is one.
				double Looks = 0.0;
				double Hips = 0.0;
				const auto Speeds = [&]
				{
					const double WasLooks = Looks;
					const double WasHips = Hips;
					Looks = Bench.LooksDeg();
					Hips = Bench.Core.GetInput().FacingYawDeg;
					const double Went = FRotator::NormalizeAxis(Looks - WasLooks) / Dt;
					return FVector2D(Went, Went - FRotator::NormalizeAxis(Hips - WasHips) / Dt);
				};
				Speeds();
				Bench.Step();
				FVector2D Speed = Speeds();
				Bench.Go(Second, Gait);
				for (double Sec = 0.0; Sec < 0.3; Sec += Dt)
				{
					Bench.Step();
					const FVector2D Now = Speeds();
					const double Jump = FMath::Min(FMath::Abs(Now.X - Speed.X), FMath::Abs(Now.Y - Speed.Y));
					MostAfter = Jump > Most ? AfterSec : MostAfter;
					Most = FMath::Max(Most, Jump);
					Speed = Now;
				}
			}
			const FString Said = FString::Printf(TEXT("%.0f instead of 110 degrees, %.2f s into a turn from a %s at "
			                                          "%.0f Hz: her head's speed changes by %.0f degrees a second"),
			                                     Second, MostAfter, GaitName(Gait), 1.0 / Dt, Most);
			AddInfo(Said);
			TestTrue(Said, Most <= (Dt > 0.03 ? MostDegPerSecAt30 : MostDegPerSec));
		}
	}
	return true;
}

/** Out of a sprint one foot brakes, one catches her and the first closes up. After that both stay where they are. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsClosesTest, "Murim.Runtime.HeroLegs.StopsWithNoStepTooMany",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsClosesTest::RunTest(const FString&)
{
	constexpr double LastStepSec = 0.5;
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Dt : GSteps)
	{
		int32 MostSteps = 0;
		double Latest = 0.0;
		for (int32 Try = 0; Kit && Try < GTries; ++Try)
		{
			FLegsBench Bench(*Kit, Dt);
			Bench.Go(0.0, EMurimHeroGait::Sprint);
			Bench.Run(2.2 + StrideSec(EMurimHeroGait::Sprint) * Try / GTries);
			Bench.Halt();
			int32 Steps = 0;
			bool bStood[2] = {true, true};
			for (double Sec = Dt; Sec < 2.0; Sec += Dt)
			{
				Bench.Step();
				for (int32 Side = 0; Side < 2; ++Side)
				{
					const bool bStands = Bench.Core.GetInput().Goals[Side].bPlanted;
					Steps += bStands && !bStood[Side] ? 1 : 0;
					Latest = bStands && !bStood[Side] ? FMath::Max(Latest, Sec) : Latest;
					bStood[Side] = bStands;
				}
			}
			MostSteps = FMath::Max(MostSteps, Steps);
		}
		const FString Said =
		    FString::Printf(TEXT("A stop from a sprint at %.0f Hz takes up to %d steps, the last %.2f s "
		                         "after she lets go"),
		                    1.0 / Dt, MostSteps, Latest);
		AddInfo(Said);
		TestTrue(Said, MostSteps <= 3 && Latest <= LastStepSec);
	}
	return true;
}

/** The clips clear her thighs. A leg posed for the ground, a corner or a stop comes up where they know nothing of it.
 */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsHandsTest, "Murim.Runtime.HeroLegs.KeepsHerHandsOffHerThighs",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsHandsTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	const TCHAR* const Cases[] = {
	    TEXT("A stop"),    TEXT("A slope"), TEXT("A corner"),     TEXT("A hard turn"), TEXT("A turn right round"),
	    TEXT("A landing"), TEXT("A start"), TEXT("A slope down"), TEXT("A flight up"), TEXT("A flight down")};
	for (int32 Case = 0; Kit && Case < 3 * UE_ARRAY_COUNT(Cases); ++Case)
	{
		const EMurimHeroGait Gait = static_cast<EMurimHeroGait>(static_cast<int32>(EMurimHeroGait::Walk) + Case % 3);
		const TCHAR* const What = Cases[Case / 3];
		double Room = 1.0e3;
		FString Around;
		for (int32 Try = 0; Try < GTries; ++Try)
		{
			FLegsBench Bench(*Kit, 1.0 / 60.0);
			constexpr double Rises[] = {0.0, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, -0.3, 0.6, -0.6};
			Bench.Floor.Rise = Rises[Case / 3];
			Bench.TreadCm = Case / 3 >= 8 ? 29.5 : 0.0;
			Bench.Root.X = Bench.Floor.Rise != 0.0 ? -200.0 : 0.0;
			Bench.Go(0.0, Gait);
			Bench.Run(Case / 3 == 6 ? 0.0 : 1.6 + StrideSec(Gait) * Try / GTries);
			Bench.Watch();
			if (Case < 3)
			{
				Bench.Halt();
			}
			else if (Case / 3 >= 2 && Case / 3 <= 4)
			{
				const double TurnDeg = Case / 3 == 2 ? 90.0 : Case / 3 == 3 ? 135.0 : 180.0;
				Bench.Go(Try % 2 == 0 ? TurnDeg : -TurnDeg, Gait);
			}
			else if (Case / 3 == 5)
			{
				Bench.Jump();
				Bench.Run(0.4);
			}
			Bench.Run(1.0);
			Around = Bench.HandRoomCm < Room ? FWorstTry::Near(Bench, Bench.HandFrame) : Around;
			Room = FMath::Min(Room, Bench.HandRoomCm);
		}
		const FString Said =
		    FString::Printf(TEXT("%s at a %s leaves %.1f cm between a hand and a thigh"), What, GaitName(Gait), Room);
		AddInfo(Said);
		if (Room < -GMostInsideThighCm)
		{
			AddError(Said + Around);
		}
	}
	return true;
}

/** One quick change after another adds up in her arms. An elbow that folds further than in the clips puts a hand in her
 * chest. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsElbowsTest, "Murim.Runtime.HeroLegs.KeepsHerHandsOffHerChest",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsElbowsTest::RunTest(const FString&)
{
	constexpr double MostFoldedDeg = 129.0;
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	double Most = 0.0;
	for (int32 Try = 0; Kit && Try < 4 * GTries; ++Try)
	{
		const EMurimHeroGait First = Try % 2 == 0 ? EMurimHeroGait::Sprint : EMurimHeroGait::Jog;
		const EMurimHeroGait Second = Try % 4 < 2 ? EMurimHeroGait::Jog : EMurimHeroGait::Sprint;
		FLegsBench Bench(*Kit, 1.0 / 60.0);
		Bench.Go(0.0, First);
		Bench.Run(1.0 + StrideSec(First) * Try / (4 * GTries));
		Bench.Watch();
		Bench.Halt();
		Bench.Run(0.05 + 0.02 * (Try % 5));
		Bench.Go(Try % 3 == 0 ? 180.0 : 90.0, Second);
		Bench.Run(0.1 + 0.03 * (Try % 7));
		Bench.Go(Try % 3 == 1 ? 180.0 : -60.0, First);
		Bench.Run(0.15);
		Bench.Halt();
		Bench.Run(0.5);
		Most = FMath::Max(Most, Bench.ElbowDeg);
	}
	const FString Said =
	    FString::Printf(TEXT("Four changes in a second fold her elbows by %.0f degrees at most"), Most);
	AddInfo(Said);
	TestTrue(Said, Most <= MostFoldedDeg);
	return true;
}

namespace
{
/** Runs her at a wall from every point of a stride and keeps the worst of it. */
struct FAtWall
{
	double ToesCm = -1.0e3;
	double FaceCm = -1.0e3;
	double HandCm = -1.0e3;
	double KneeCm = -1.0e3;
	double DriftCm = 0.0;
	double UpCm = 0.0;
	double UnderCm = 0.0;
	double HeldBackCm = 0.0;
	double HoldsCmPerSec = 0.0;
	double PopDeg = 0.0;
	double MostPopDeg = GMostDegAtWall;
	FString Around; // What went on where a foot slid the most, or else where the toes went furthest in

	void Take(const FLegsBench& Bench)
	{
		Around = Bench.WorstDriftCm > FMath::Max(DriftCm, GMostDriftCm) ? FWorstTry::Near(Bench, Bench.DriftFrame)
		         : Bench.InWallCm > ToesCm && DriftCm <= GMostDriftCm   ? FWorstTry::Near(Bench, Bench.InWallFrame)
		                                                                : Around;
		ToesCm = FMath::Max(ToesCm, Bench.InWallCm);
		FaceCm = FMath::Max(FaceCm, Bench.FaceInWallCm);
		HandCm = FMath::Max(HandCm, Bench.HandInWallCm);
		KneeCm = FMath::Max(KneeCm, Bench.KneeInWallCm);
		DriftCm = FMath::Max(DriftCm, Bench.WorstDriftCm);
		UpCm = FMath::Max(UpCm, Bench.HeldUpCm);
		UnderCm = FMath::Max(UnderCm, Bench.UnderFloorCm);
		HeldBackCm = FMath::Max(HeldBackCm, Bench.MostHeldBackCm);
		HoldsCmPerSec = FMath::Max(HoldsCmPerSec, Bench.HoldsCmPerSec);
		PopDeg = FMath::Max(PopDeg, Bench.Worst.Deg);
	}
	FString Say() const
	{
		return FString::Printf(
		    TEXT("toes %.1f cm in it, face %.1f, hand %.1f, knee %.1f, a standing foot slides %.1f, ")
		        TEXT("is %.1f over and %.1f under the ground, a swinging one is held back %.1f at up to %.0f cm/s, ")
		            TEXT("a leg pops %.0f degrees"),
		    ToesCm, FaceCm, HandCm, KneeCm, DriftCm, UpCm, UnderCm, HeldBackCm, HoldsCmPerSec, PopDeg);
	}
	bool IsClear(double MostCm) const
	{
		return ToesCm <= MostCm && FaceCm <= MostCm && HandCm <= MostCm && KneeCm <= MostCm;
	}
	bool Stands() const
	{
		return DriftCm <= GMostDriftCm && UpCm <= GFloatsCm && UnderCm <= GMostUnderCm;
	}
	bool IsSmooth() const
	{
		return PopDeg <= MostPopDeg && HoldsCmPerSec <= GMostHoldsCmPerSec + 1.0;
	}
};

/** Every other time she lets go of the key as she gets there, and brakes with her nose at the wall. */
void RunAtWall(FLegsBench& Bench, EMurimHeroGait Gait, int32 Try)
{
	Bench.Go(0.0, Gait);
	Bench.Run(1.0);
	const double FarCm = 150.0 + 20.0 * Try;
	const double SpeedCmPerSec = Bench.Model.GetMotion().SpeedCmPerSec;
	Bench.Floor.WallCm = Bench.Root.X + FarCm;
	Bench.Watch();
	Bench.Run((FarCm - GBodyCm) / SpeedCmPerSec + 0.05 * (Try % 4));
	Bench.Run(Try % 2 == 0 ? 0.0 : 0.8);
	Bench.Halt();
	Bench.Run(0.8);
}
} // namespace

/** Her body stops at a wall. The foot that was on its way there has to stop as well, and comes down in front of it. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsWallTest, "Murim.Runtime.HeroLegs.KeepsOutOfWalls",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsWallTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Rate : {30.0, 60.0, 120.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FAtWall Worst;
			Worst.MostPopDeg = Rate < 50.0 ? GMostDegAFrame : GMostDegAtWall;
			for (int32 Try = 0; Kit && Try < 2 * GTries; ++Try)
			{
				FLegsBench Bench(*Kit, 1.0 / Rate);
				RunAtWall(Bench, Gait, Try);
				Worst.Take(Bench);
			}
			const FString Said =
			    FString::Printf(TEXT("%s at a wall, %.0f fps: %s"), GaitName(Gait), Rate, *Worst.Say());
			AddInfo(Said);
			TestTrue(Said + Worst.Around, Worst.IsClear(GMostInWallCm) && Worst.Stands() && Worst.IsSmooth());
		}
	}
	return true;
}

/** The floor of a house is higher than the street, and the ground behind a garden wall may be lower. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsBehindWallTest, "Murim.Runtime.HeroLegs.StandsInFrontOfWalls",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsBehindWallTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Behind : {40.0, -50.0, -400.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FAtWall Worst;
			for (int32 Try = 0; Kit && Try < 2 * GTries; ++Try)
			{
				FLegsBench Bench(*Kit, 1.0 / 60.0);
				Bench.Floor.BehindCm = Behind;
				RunAtWall(Bench, Gait, Try);
				Worst.Take(Bench);
			}
			const FString Said = FString::Printf(TEXT("%s, the ground behind the wall %.0f cm higher: %s"),
			                                     GaitName(Gait), Behind, *Worst.Say());
			AddInfo(Said);
			TestTrue(Said + Worst.Around, Worst.IsClear(GMostInWallCm) && Worst.Stands() && Worst.IsSmooth());
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsPostTest, "Murim.Runtime.HeroLegs.StopsAtAThinPost",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsPostTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	FAtWall Worst;
	for (int32 Try = 0; Kit && Try < 2 * GTries; ++Try)
	{
		FLegsBench Bench(*Kit, 1.0 / 60.0);
		Bench.Floor.PostCm = 4.0;
		RunAtWall(Bench, EMurimHeroGait::Jog, Try);
		Worst.Take(Bench);
	}
	const FString Said = FString::Printf(TEXT("jog at a post 8 cm thick: %s"), *Worst.Say());
	AddInfo(Said);
	// A hand may pass beside it. Her feet come down too near to the middle for that.
	TestTrue(Said, FMath::Max(Worst.FaceCm, Worst.ToesCm) <= GMostInWallCm && Worst.Stands() && Worst.IsSmooth());
	return true;
}

/** One that comes into the way of a foot from the side moves it over in a few frames and not in one. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsPassesPostTest, "Murim.Runtime.HeroLegs.GoesPastAThinPost",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsPassesPostTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	double MostHeldCm = 0.0;
	for (const double AsideCm : {8.0, 20.0, 32.0, 40.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FAtWall Worst;
			for (int32 Try = 0; Kit && Try < 4 * GTries; ++Try)
			{
				FLegsBench Bench(*Kit, 1.0 / 60.0);
				Bench.Go(0.0, Gait);
				Bench.Run(1.0);
				Bench.Floor.PostCm = 4.0;
				Bench.Floor.WallCm = Bench.Root.X + 150.0 + 20.0 * (Try / 2);
				Bench.Floor.PostAtCm = Bench.Root.Y + (Try % 2 == 0 ? AsideCm : -AsideCm);
				Bench.Watch();
				Bench.Run(1.2);
				Worst.Take(Bench);
			}
			const FString Said =
			    FString::Printf(TEXT("%s past a post %.0f cm aside: %s"), GaitName(Gait), AsideCm, *Worst.Say());
			AddInfo(Said);
			TestTrue(Said + Worst.Around, Worst.Stands() && Worst.IsSmooth());
			MostHeldCm = FMath::Max(MostHeldCm, Worst.HeldBackCm);
		}
	}
	TestTrue(FString::Printf(TEXT("a foot is held back %.1f cm at a post"), MostHeldCm), MostHeldCm > 5.0);
	for (const double TurnDeg : {30.0, 60.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FAtWall Worst;
			for (int32 Try = 0; Kit && Try < 6 * GTries; ++Try)
			{
				FLegsBench Bench(*Kit, 1.0 / 120.0); // Here a post comes in at once and not over a frame
				Bench.Go(0.0, Gait);
				Bench.Run(1.0 + StrideSec(Gait) * (Try % GTries) / GTries);
				const FVector Post =
				    MurimHeroMath::YawQuat(TurnDeg).GetForwardVector() * (50.0 + 15.0 * (Try / GTries));
				Bench.Floor.PostCm = 4.0;
				Bench.Floor.WallCm = Bench.Root.X + 20.0 + Post.X;
				Bench.Floor.PostAtCm = Bench.Root.Y + Post.Y;
				Bench.Watch();
				Bench.Go(TurnDeg, Gait);
				Bench.Run(0.8);
				Worst.Take(Bench);
			}
			const FString Said =
			    FString::Printf(TEXT("%s, turning %.0f degrees to a post: %s"), GaitName(Gait), TurnDeg, *Worst.Say());
			AddInfo(Said);
			// The foot behind her is off already when the post stops her, and may graze the ground on its way.
			TestTrue(Said + Worst.Around, Worst.UnderCm <= GMostUnderCm && Worst.IsSmooth());
		}
	}
	return true;
}

/** Her body stops in the air as well, with her legs spread for a leap. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsLeapsAtWallTest, "Murim.Runtime.HeroLegs.LeapsAtAWall",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsLeapsAtWallTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
	{
		FAtWall Worst;
		for (int32 Try = 0; Kit && Try < 3 * GTries; ++Try)
		{
			FLegsBench Bench(*Kit, 1.0 / 60.0);
			Bench.Go(0.0, Gait);
			Bench.Run(1.0 + 0.02 * (Try % GTries));
			Bench.Floor.WallCm = Bench.Root.X + 60.0 * (1 << (Try / GTries)); // 60, 120 and 240
			Bench.Watch();
			Bench.Jump();
			Bench.Run(1.2);
			Bench.Halt();
			Bench.Run(0.6);
			Worst.Take(Bench);
		}
		const FString Said = FString::Printf(TEXT("%s, a leap at a wall: %s"), GaitName(Gait), *Worst.Say());
		AddInfo(Said);
		TestTrue(Said + Worst.Around, Worst.IsClear(GMostInLeapCm) && Worst.Stands() && Worst.IsSmooth());
	}
	return true;
}

/** She goes on along a wall that she meets at an angle, and keeps her feet, knees, hands and face on her side of it. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsAslantTest, "Murim.Runtime.HeroLegs.SlidesAlongWalls",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsAslantTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double YawDeg : {25.0, 50.0, 75.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FAtWall Worst;
			for (int32 Try = 0; Kit && Try < GTries; ++Try)
			{
				FLegsBench Bench(*Kit, 1.0 / 60.0);
				Bench.Go(YawDeg, Gait);
				Bench.Run(1.0);
				Bench.Floor.WallCm = Bench.Root.X + 100.0 + 15.0 * Try;
				Bench.Watch();
				Bench.Run(1.2);
				Bench.Go(YawDeg + 180.0, Gait); // And back off it
				Bench.Run(0.8);
				Worst.Take(Bench);
			}
			const FString Said =
			    FString::Printf(TEXT("%s at a wall %.0f degrees aside: %s"), GaitName(Gait), YawDeg, *Worst.Say());
			AddInfo(Said);
			TestTrue(Said + Worst.Around, Worst.IsClear(GMostInLeapCm) && Worst.Stands() && Worst.IsSmooth());
		}
	}
	return true;
}

/** Reverse alongside a wall, where clearance ahead says nothing about a sideways swing. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWallCutTest, "Murim.Runtime.HeroLegs.ReversesBesideAWall",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroWallCutTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit)
	{
		return false;
	}
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FAtWall Worst;
			for (int32 Try = 0; Try < GTries; ++Try)
			{
				FLegsBench Bench(*Kit, Dt);
				Bench.Go(90.0, Gait);
				Bench.Run(1.0 + StrideSec(Gait) * Try / GTries);
				Bench.Floor.WallCm = Bench.Root.X + GBodyCm + 4.0;
				Bench.Watch();
				Bench.Go(-90.0, Gait);
				Bench.Run(0.23);
				Bench.Go(90.0, Gait);
				Bench.Run(0.7);
				if (Bench.Worst.Deg > AtRate(40.0, Dt, GMostDegAFrame))
				{
					AddInfo(FString::Printf(TEXT("Phase %d, %s at %.3f s"), Try, *Bench.Worst.Bone.ToString(),
					                        Bench.Worst.AtSec) +
					        FWorstTry::Near(Bench, Bench.Worst.Frame));
				}
				Worst.Take(Bench);
			}
			const FString What = FString::Printf(TEXT("%s reversing beside a wall at %.0f Hz, %s"), GaitName(Gait),
			                                     1.0 / Dt, *Worst.Say());
			AddInfo(What);
			TestTrue(What, Worst.ToesCm <= GMostInWallCm && Worst.HandCm <= GMostInWallCm &&
			                   Worst.DriftCm <= GMostDriftCm && Worst.PopDeg <= AtRate(40.0, Dt, GMostDegAFrame));
		}
	}
	return !HasAnyErrors();
}

/** A wall beside her is in nobody's way. She turns away from it on the same feet as on open ground. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsBesideWallTest, "Murim.Runtime.HeroLegs.TurnsAwayFromAWallBesideHer",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsBesideWallTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double TurnDeg : {20.0, 45.0, 90.0, 135.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			double OffCm = 0.0;
			for (int32 Try = 0; Kit && Try < GTries; ++Try)
			{
				FLegsBench Open(*Kit, 1.0 / 60.0);
				FLegsBench Beside(*Kit, 1.0 / 60.0);
				for (FLegsBench* Bench : {&Open, &Beside})
				{
					Bench->Go(90.0, Gait);
					Bench->Run(1.0 + StrideSec(Gait) * Try / GTries);
					Bench->Go(90.0 + TurnDeg, Gait);
				}
				Beside.Floor.WallCm = Beside.Root.X + GBodyCm + 0.5;
				for (int32 Frame = 0; Frame < 60; ++Frame)
				{
					Open.Step();
					Beside.Step();
					for (int32 Side = 0; Side < 2; ++Side)
					{
						OffCm = FMath::Max(OffCm, FVector::Dist(Open.Core.GetResult().Prints[Side].BallCm,
						                                        Beside.Core.GetResult().Prints[Side].BallCm));
					}
				}
			}
			const FString Said =
			    FString::Printf(TEXT("%s, %.0f degrees away from a wall beside her: a foot is %.2f cm off"),
			                    GaitName(Gait), TurnDeg, OffCm);
			AddInfo(Said);
			TestTrue(Said, OffCm <= 0.1);
		}
	}
	return true;
}

/** Steep ground ahead is no wall, and a long stride finds it. No foot is held back there and none goes under it. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroLegsSteepTest, "Murim.Runtime.HeroLegs.TakesASlopeForNoWall",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroLegsSteepTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	for (const double Deg : {15.0, 30.0, 45.0})
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Walk, EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const double FromCm : {0.0, 200.0})
			{
				double HeldCm = 0.0;
				double GaveCm = 0.0;
				FLegsBench Bench(*Kit, 1.0 / 60.0);
				Bench.Floor.Rise = FMath::Tan(FMath::DegreesToRadians(Deg));
				Bench.Root.X = -FromCm;
				Bench.Go(0.0, Gait);
				for (int32 Frame = 0; Frame < 150; ++Frame)
				{
					Bench.Step();
					const FMurimHeroPoseInput& Input = Bench.Core.GetInput();
					HeldCm = FMath::Max3(HeldCm, Input.Goals[0].HeldBackCm.Size(), Input.Goals[1].HeldBackCm.Size());
					GaveCm = FMath::Max3(GaveCm, Input.Lean.HipsBackCm,
					                     FMath::Max(Input.Lean.ArmBackDeg[0], Input.Lean.ArmBackDeg[1]));
				}
				const FString Said = FString::Printf(
				    TEXT("%s up %.0f degrees from %.0f cm before it: a foot is held back %.2f cm, her hips or arms "
				         "%.2f, ") TEXT("a sole is %.1f under the ground, a leg pops %.1f degrees"),
				    GaitName(Gait), Deg, FromCm, HeldCm, GaveCm, Bench.UnderFloorCm, Bench.Worst.Deg);
				AddInfo(Said);
				TestTrue(Said, HeldCm <= 0.01 && GaveCm <= 0.01 &&
				                   Bench.UnderFloorCm <= (Deg > 40.0 ? GMostUnderSteepCm : GMostUnderSlopeCm));
			}
		}
	}
	return true;
}

namespace
{
void CheckFirstSteps(FAutomationTestBase& Test, FLegsBench& Bench, const FString& What)
{
	const double Dt = Bench.Dt;
	// Both feet start down. The first two new contacts must be the
	// right push and the left strike shared with the loop.
	double Strike[2] = {};
	for (int32 Frame = 1; Frame * Dt <= 0.5; ++Frame)
	{
		const FMurimHeroPoseResult& Last = Bench.Core.GetResult();
		const bool Before[] = {Last.bPlanted[0], Last.bPlanted[1]};
		Bench.Step();
		const FMurimHeroPoseResult& Now = Bench.Core.GetResult();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			if (Strike[Side] == 0.0 && !Before[Side] && Now.bPlanted[Side])
			{
				Strike[Side] = Frame * Dt;
			}
		}
	}
	Test.AddInfo(FString::Printf(TEXT("%s lands right at %.3f s, left at %.3f s"), *What, Strike[1], Strike[0]));
	Test.TestTrue(What + TEXT(" brings the right foot down in the first push"),
	              Strike[1] >= 0.10 && Strike[1] <= 0.21 + Dt);
	Test.TestTrue(What + TEXT(" steps straight into the left strike"),
	              FMath::IsNearlyEqual(Strike[0] - Strike[1], 0.20, 0.03 + Dt));
}

bool HasBothArms(const FMurimHeroRig& Rig)
{
	for (int32 Side = 0; Side < 2; ++Side)
	{
		if (Rig.UpperArms[Side] == INDEX_NONE || Rig.LowerArms[Side] == INDEX_NONE || Rig.Hands[Side] == INDEX_NONE ||
		    Rig.Fingers[Side] == INDEX_NONE)
		{
			return false;
		}
	}
	return true;
}

/** Speed of the following link towards a minimum as the leading one reverses. */
double SpeedAtReversal(const TArray<double>& Lead, const TArray<double>& Following, double Window, double Dt)
{
	const double Extreme = FMath::Min(Lead);
	double Speed = 0.0;
	int32 Swings = 0;
	for (int32 I = 1; I + 1 < Lead.Num(); ++I)
	{
		if (Lead[I] > Extreme + Window || Lead[I] >= Lead[I - 1] || Lead[I] > Lead[I + 1])
		{
			continue;
		}
		// The vertex of a parabola through the three leading samples, in frames from I.
		const double Bend = Lead[I - 1] + Lead[I + 1] - 2.0 * Lead[I];
		const double Offset = 0.5 * (Lead[I - 1] - Lead[I + 1]) / Bend;
		const double Change = Following[I - 1] + Following[I + 1] - 2.0 * Following[I];
		Speed += (0.5 * (Following[I - 1] - Following[I + 1]) - Offset * Change) / Dt;
		++Swings;
	}
	return Swings >= 2 ? Speed / Swings : 0.0;
}

struct FArmSwing
{
	TArray<double> ElbowCm, WristCm;
	TArray<double> ForearmDeg, HandDeg;

	void Record(const TArray<FTransform>& Pose, const FMurimHeroRig& Rig, int32 Side, const FVector& Forward)
	{
		const FVector Shoulder = Pose[Rig.UpperArms[Side]].GetLocation();
		const FVector Elbow = Pose[Rig.LowerArms[Side]].GetLocation();
		const FVector Wrist = Pose[Rig.Hands[Side]].GetLocation();
		ElbowCm.Add(FVector::DotProduct(Elbow - Shoulder, Forward));
		WristCm.Add(FVector::DotProduct(Wrist - Shoulder, Forward));
		// The backswing has its minimum behind the shoulder. At the front measure the angle back from vertical
		// so that the forward extreme is again a minimum.
		const auto Angle = [&](const FVector& Link)
		{ return FMath::RadiansToDegrees(FMath::Atan2(-FVector::DotProduct(Link, Forward), -Link.Z)); };
		ForearmDeg.Add(Angle(Wrist - Elbow));
		HandDeg.Add(Angle(Pose[Rig.Fingers[Side]].GetLocation() - Wrist));
	}

	void Check(FAutomationTestBase& Test, const FString& What, double Dt) const
	{
		const double BackSpeed = SpeedAtReversal(ElbowCm, WristCm, 1.0, Dt);
		const double AheadSpeed = SpeedAtReversal(ForearmDeg, HandDeg, 6.0, Dt);
		const double Back = FMath::Min(WristCm);
		const double Range = FMath::Max(WristCm) - Back;
		int32 AtBack = 0;
		for (const double Forward : WristCm)
		{
			AtBack += Forward < Back + 1.0 ? 1 : 0;
		}
		Test.AddInfo(
		    FString::Printf(TEXT("%s wrist travels %.1f cm, within 1 cm of the back for %.1f%% of the run, "
		                         "%.1f cm/s back when the elbow turns, hand %.1f deg/s forward when the forearm turns"),
		                    *What, Range, 100.0 * AtBack / WristCm.Num(), BackSpeed, AheadSpeed));
		Test.TestTrue(What + TEXT(" keeps the wrist moving as the elbow turns"), BackSpeed > 15.0 && BackSpeed < 55.0);
		Test.TestTrue(What + TEXT(" lets the hand follow through at the front"),
		              AheadSpeed > 5.0 && AheadSpeed < 240.0);
		Test.TestTrue(What + TEXT(" swings through and returns without parking a wrist"),
		              Range > 44.0 && Range < 61.0 && AtBack < 0.18 * WristCm.Num());
	}
};

void CheckStride(FAutomationTestBase& Test, FLegsBench& Bench, EMurimHeroGait Gait, const FString& What)
{
	const FMurimHeroRig& Rig = Bench.Rig;
	const FQuat Face = MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
	if (!Test.TestTrue(What + TEXT(" has both arm chains"), HasBothArms(Rig)))
	{
		return;
	}
	Bench.Run(1.4);
	Bench.Watch();
	FArmSwing Arms[2];
	double Low = UE_BIG_NUMBER;
	double High = -UE_BIG_NUMBER;
	int32 Opposed = 0;
	const int32 Frames = FMath::RoundToInt32(4.0 * StrideSec(Gait) / Bench.Dt);
	for (int32 Frame = 0; Frame < Frames; ++Frame)
	{
		Bench.Step();
		const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
		const auto TurnOf = [&](int32 Bone)
		{
			const FQuat Turn = Pose[Bone].GetRotation() * Rig.RefComponent[Bone].GetRotation().Inverse();
			return Face.UnrotateVector(Turn.RotateVector(Face.GetForwardVector())).Y;
		};
		const double Hips = TurnOf(Rig.Pelvis);
		Low = FMath::Min(Low, Hips);
		High = FMath::Max(High, Hips);
		Opposed += Hips * TurnOf(Rig.Chest) < 0.0 ? 1 : 0;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			Arms[Side].Record(Pose, Rig, Side, Face.GetForwardVector());
		}
	}
	const double Twist = FMath::RadiansToDegrees(FMath::Asin(High) - FMath::Asin(Low));
	Test.AddInfo(FString::Printf(TEXT("%s pelvis turns %.1f degrees, against the ribs %.0f%% of the stride"), *What,
	                             Twist, 100.0 * Opposed / Frames));
	Test.TestTrue(What + TEXT(" transfers weight without winding up the waist"),
	              Twist > 12.0 && Twist < 24.0 && Opposed > Frames * 0.70);
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Arms[Side].Check(Test, What, Bench.Dt);
	}
	Test.TestTrue(What + TEXT(" keeps contact"), Bench.WorstDriftCm <= GMostDriftCm && Bench.WorstFloatCm <= GFloatsCm);
}

struct FChangeOfDirection
{
	double AngleDeg;
	double HoldSec;
};

/** With a key on either diagonal she keeps pace. With opposite keys she can plant and reverse. */
struct FLegClearance
{
	double AnklesCm = UE_BIG_NUMBER;
	double DistanceCm = UE_BIG_NUMBER;
	double KneesCm = UE_BIG_NUMBER;
	double HandsCm = UE_BIG_NUMBER;
	double Slowest = UE_BIG_NUMBER;
	double TrailingCm = 0.0;
	int32 TrailingSamples = 0;
	int32 MissedSupports = 0;

	void WatchReach(FLegsBench& Bench, bool bAllowRoll)
	{
		const FVector Forward = MurimHeroMath::YawQuat(Bench.Rig.ForwardYawDeg).GetForwardVector();
		const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
		// At push-off a straight knee is natural. Once free, measure how far a still extended leg
		// trails the hip in the horizontal plane, including the distance across the old heading.
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimHeroLeg& Leg = Bench.Rig.Legs[Side];
			const FVector Reach = Pose[Leg.Foot].GetLocation() - Pose[Leg.Thigh].GetLocation();
			const FMurimHeroPoseInput& Input = Bench.Core.GetInput();
			if (Input.Score.bTurnsOnBall && Bench.Core.GetResult().bOutOfReach[Side])
			{
				++MissedSupports;
			}
			// In a reversal or a running start the heel can roll over the same ball until the toes lift clear.
			const bool bRolling = bAllowRoll && (Input.Score.Feet[Side].bPlant || Input.Goals[Side].LiftCm < 7.0);
			if (bRolling || Input.Goals[Side].bPlanted || FVector::DotProduct(Reach, Forward) >= 0.0)
			{
				continue;
			}
			++TrailingSamples;
			if (Reach.Size() >= 0.96 * Leg.LengthCm())
			{
				TrailingCm = FMath::Max(TrailingCm, Reach.Size2D());
			}
		}
	}

	void Follow(FLegsBench& Bench, EMurimHeroGait Gait, const FChangeOfDirection& Change)
	{
		const FMurimHeroRig& Rig = Bench.Rig;
		const FQuat Face = MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
		const FVector Right = Face.GetRightVector();
		for (int32 Cut = 0; Cut < 7; ++Cut)
		{
			Bench.Go(Cut == 6 ? 0.0 : Cut % 2 ? -Change.AngleDeg : Change.AngleDeg, Gait);
			const double Sec = Cut == 6 ? 0.6 : Change.HoldSec + (Cut % 2) * 0.025;
			for (int32 Frame = FMath::RoundToInt32(Sec / Bench.Dt); Frame > 0; --Frame)
			{
				Bench.Step();
				const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
				const auto Gap = [&](int32 L, int32 R) { return Pose[R].GetLocation() - Pose[L].GetLocation(); };
				const FVector Ankles = Gap(Rig.Legs[0].Foot, Rig.Legs[1].Foot);
				const FVector Knees = Gap(Rig.Legs[0].Calf, Rig.Legs[1].Calf);
				AnklesCm = FMath::Min(AnklesCm, FVector::DotProduct(Ankles, Right));
				DistanceCm = FMath::Min(DistanceCm, Ankles.Size());
				KneesCm = FMath::Min(KneesCm, FVector::DotProduct(Knees, Right));
				Slowest = FMath::Min(Slowest, Bench.Model.GetMotion().SpeedCmPerSec);
				WatchReach(Bench, Change.AngleDeg >= 90.0);
			}
		}
		HandsCm = FMath::Min(HandsCm, Bench.HandRoomCm);
	}
};

/** Vary the time of the steering request, including the earliest push out of the start clip. */
void CheckStartRecovery(FAutomationTestBase& Test, const FLegsKit& Kit)
{
	for (const double Dt : {1.0 / 15.0, 1.0 / 30.0, 1.0 / 60.0, 1.0 / 120.0})
	{
		FLegClearance Sweep;
		for (int32 Start = 10; Start <= 24; ++Start)
		{
			for (const double Turn : {-45.0, 45.0})
			{
				FLegsBench Bench(Kit, Dt);
				Bench.Run(0.2);
				Bench.Go(0.0, EMurimHeroGait::Sprint);
				Bench.Run(Start / 60.0);
				Bench.Go(Turn, EMurimHeroGait::Sprint);
				for (int32 Frame = FMath::RoundToInt32(0.65 / Dt); Frame > 0; --Frame)
				{
					Bench.Step();
					Sweep.WatchReach(Bench, true);
				}
			}
		}
		const FString What = FString::Printf(
		    TEXT("Sprint starts at %.0f Hz, %.2f cm trailing at near-full extension after toe clearance"), 1.0 / Dt,
		    Sweep.TrailingCm);
		Test.AddInfo(What);
		Test.TestTrue(What, Sweep.TrailingSamples > 0 && Sweep.TrailingCm <= 51.0);
	}
}

} // namespace

namespace
{
// Oriented heel-to-toe capsules catch contact between a heel and a toe
// even when the ankles are on opposite sides of the body.
double SandalGapCm(const FLegsBench& Bench)
{
	const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
	FVector Heel[2];
	FVector Toe[2];
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FMurimHeroLeg& Leg = Bench.Rig.Legs[Side];
		const FTransform& Foot = Pose[Leg.Foot];
		const FQuat Along = Foot.GetRotation() * Leg.FlatFromFoot.Inverse();
		const FVector Centre = Foot.GetLocation() + Along.GetUpVector() * (Leg.BallFromAnkle.Z + 3.5);
		Heel[Side] = Centre - Along.GetForwardVector() * 1.5;
		Toe[Side] = Centre + Along.GetForwardVector() * (Leg.BallFromAnkle.X + 2.5);
	}
	FVector A;
	FVector B;
	FMath::SegmentDistToSegmentSafe(Heel[0], Toe[0], Heel[1], Toe[1], A, B);
	return FVector::Dist(A, B);
}

double NearestSoles(FLegsBench& Bench, double Seconds)
{
	double Nearest = UE_BIG_NUMBER;
	for (int32 Frame = FMath::RoundToInt(Seconds / Bench.Dt); Frame > 0; --Frame)
	{
		Bench.Step();
		Nearest = FMath::Min(Nearest, SandalGapCm(Bench));
	}
	return Nearest;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSandalTest, "Murim.Runtime.HeroLegs.SandalsDuringTransfer",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroSandalTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit)
	{
		return false;
	}
	constexpr EMurimHeroGait Jog = EMurimHeroGait::Jog;
	for (const double Dt : GSteps)
	{
		for (const bool bRestart : {false, true})
		{
			FLegsBench Bench(*Kit, Dt);
			Bench.Run(0.3);
			Bench.Go(0.0, Jog);
			Bench.Run(bRestart ? 1.0 + StrideSec(Jog) * 0.75 : 2.2 + StrideSec(Jog) * 14.0 / 16.0);
			Bench.Watch();
			double Least = UE_BIG_NUMBER;
			if (bRestart)
			{
				Bench.Halt();
				Least = NearestSoles(Bench, 0.16);
				Bench.Go(180.0, Jog);
				Least = FMath::Min(Least, NearestSoles(Bench, 0.20));
				Bench.Halt();
				Least = FMath::Min(Least, NearestSoles(Bench, 0.70));
			}
			else
			{
				for (int32 Pair = 0; Pair < 3; ++Pair)
				{
					Bench.Go(90.0, Jog);
					Least = FMath::Min(Least, NearestSoles(Bench, 0.21));
					Bench.Go(-90.0, Jog);
					Least = FMath::Min(Least, NearestSoles(Bench, 0.235));
				}
				Bench.Go(0.0, Jog);
				Least = FMath::Min(Least, NearestSoles(Bench, 0.60));
			}
			const FString What =
			    FString::Printf(TEXT("%s at %.0f Hz, sandal axes %.2f cm apart, drift %.2f cm"),
			                    bRestart ? TEXT("Restart") : TEXT("Reversals"), 1.0 / Dt, Least, Bench.WorstDriftCm);
			AddInfo(What);
			TestTrue(What, Least >= 7.0 && Bench.WorstDriftCm <= GMostDriftCm);
		}
	}
	return !HasAnyErrors();
}

// A longer pause leaves both soles down at the start of a turn. The sprint
// changes support much faster and can catch the trailing heel on the next cut.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPivotSolesTest, "Murim.Runtime.HeroLegs.SandalsLeavingSupport",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroPivotSolesTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit)
	{
		return false;
	}
	for (const double Dt : GSteps)
	{
		for (const bool bSprint : {false, true})
		{
			const EMurimHeroGait Gait = bSprint ? EMurimHeroGait::Sprint : EMurimHeroGait::Jog;
			FLegsBench Bench(*Kit, Dt);
			Bench.Run(bSprint ? 0.2 : 0.3);
			Bench.Go(0.0, Gait);
			Bench.Run(2.2 + StrideSec(Gait) * (bSprint ? 10.0 : 5.0) / 16.0);
			Bench.Watch();
			double Least = UE_BIG_NUMBER;
			if (bSprint)
			{
				for (int32 Turn = 0; Turn < 6; ++Turn)
				{
					Bench.Go(Turn % 2 ? -90.0 : 90.0, Gait);
					Least = FMath::Min(Least, NearestSoles(Bench, Turn % 2 ? 0.235 : 0.21));
				}
				Bench.Go(0.0, Gait);
				Least = FMath::Min(Least, NearestSoles(Bench, 0.60));
			}
			else
			{
				Bench.Halt();
				Bench.Run(0.3);
				Bench.Go(180.0, Gait);
				Least = NearestSoles(Bench, 1.0);
			}
			const FString Said = FString::Printf(TEXT("%s leaving support at %.0f Hz, axes %.2f cm, drift %.2f cm"),
			                                     GaitName(Gait), 1.0 / Dt, Least, Bench.WorstDriftCm);
			AddInfo(Said);
			TestTrue(Said, Least >= 7.0 && Bench.WorstDriftCm <= GMostDriftCm);
		}
	}
	return !HasAnyErrors();
}

namespace
{
/** Measure from the upper arm so turning the shoulder alone cannot count as follow-through. */
struct FArmFollow
{
	double FoldDeg = 0.0;
	double TrailDeg = 0.0;
	double ReturnDeg = 0.0;
	double LastDeg = 0.0;
	bool bTrailedFirst = false;

	void Measure(const FLegsBench& Bench, const FMurimHeroPoser& Plain, int32 Side)
	{
		const int32 Elbow = Bench.Rig.LowerArms[Side];
		const int32 Hand = Bench.Rig.Hands[Side];
		const TArray<FTransform>& A = Plain.GetLocal();
		const TArray<FTransform>& B = Bench.Core.GetPoser().GetLocal();
		const FQuat ForearmA = A[Elbow].GetRotation();
		const FQuat ForearmB = B[Elbow].GetRotation();
		const double Fold = FMath::RadiansToDegrees(ForearmA.AngularDistance(ForearmB));
		const FQuat PalmA = ForearmA * A[Hand].GetRotation();
		const FQuat PalmB = ForearmB * B[Hand].GetRotation();
		const double Palm = FMath::RadiansToDegrees(PalmA.AngularDistance(PalmB));
		// A lead before the first lag is the wrong order, even if both maxima are large.
		// Detect the order above noise. The repeated turns separately check the peak sizes.
		constexpr double OnsetDeg = 0.1;
		bTrailedFirst |= Fold - Palm > OnsetDeg && ReturnDeg <= OnsetDeg;
		FoldDeg = FMath::Max(FoldDeg, Fold);
		TrailDeg = FMath::Max(TrailDeg, Fold - Palm);
		ReturnDeg = FMath::Max(ReturnDeg, Palm - Fold);
		LastDeg = FMath::Max(Fold, Palm);
	}
};
} // namespace

/** Compare the same clip samples with and without turn balance through three pairs of diagonal cuts. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroArmFollowTest, "Murim.Runtime.HeroLegs.ArmsFollowThrough",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroArmFollowTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit || !TestTrue(TEXT("Has both arm chains"), HasBothArms(Kit->GetRig())))
	{
		return false;
	}
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FLegsBench Bench(*Kit, Dt);
			FMurimHeroPoser Plain;
			Plain.Init(Bench.Rig);
			FArmFollow Arms[2];
			const auto Run = [&](double YawDeg, double Sec)
			{
				Bench.Go(YawDeg, Gait);
				for (int32 Frame = FMath::RoundToInt32(Sec / Dt); Frame > 0; --Frame)
				{
					Bench.Step();
					FMurimHeroPoseInput Input = Bench.Core.GetInput();
					for (int32 Side = 0; Side < 2; ++Side)
					{
						Input.Lean.ElbowDeg[Side] = Input.Lean.HandDeg[Side] = 0.0;
					}
					Plain.Evaluate(Bench.Core.Clips, Input, [&](EMurimHeroClip Clip, double At, TArray<FTransform>& Out)
					               { Kit->Sample(Clip, At, Out); });
					Arms[0].Measure(Bench, Plain, 0);
					Arms[1].Measure(Bench, Plain, 1);
				}
			};
			Run(0.0, 1.4);
			for (int32 Pair = 0; Pair < 3; ++Pair)
			{
				Run(45.0, 0.20);
				Run(-45.0, 0.225);
			}
			Run(0.0, 2.0 * StrideSec(Gait));
			for (int32 Side = 0; Side < 2; ++Side)
			{
				const FArmFollow& Arm = Arms[Side];
				const FString What = FString::Printf(
				    TEXT("%s at %.0f Hz, arm %d folds %.2f degrees, palm trails %.2f, follows through %.2f, left %.3f"),
				    GaitName(Gait), 1.0 / Dt, Side, Arm.FoldDeg, Arm.TrailDeg, Arm.ReturnDeg, Arm.LastDeg);
				AddInfo(What);
				TestTrue(What, Arm.FoldDeg > 2.0 && Arm.FoldDeg < 10.0 && Arm.TrailDeg > 0.3 && Arm.ReturnDeg > 0.3 &&
				                   Arm.LastDeg < 0.05);
			}
			// A single right corner, then the left corner back to the original heading.
			// Start a fresh trace for each outside arm so separate turns cannot supply the two halves.
			for (int32 Outside = 0; Outside < 2; ++Outside)
			{
				FArmFollow& Arm = Arms[Outside];
				Arm = FArmFollow{};
				Run(Outside == 0 ? 45.0 : 0.0, 2.0 * StrideSec(Gait));
				const FString What =
				    FString::Printf(TEXT("%s at %.0f Hz, outside arm %d trails %.2f then leads %.2f in one corner"),
				                    GaitName(Gait), 1.0 / Dt, Outside, Arm.TrailDeg, Arm.ReturnDeg);
				AddInfo(What);
				TestTrue(What, Arm.bTrailedFirst && Arm.ReturnDeg > 0.3);
			}
		}
	}
	return !HasAnyErrors();
}

/** Measure the loaded run after the solver, including the guard that can move a wrist past a thigh. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroRunningStrideTest, "Murim.Runtime.HeroLegs.RunningStride",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroRunningStrideTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit)
	{
		return false;
	}
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			FLegsBench Bench(*Kit, Dt);
			Bench.Run(0.3);
			Bench.Go(0.0, Gait);
			const FString What = FString::Printf(TEXT("%s at %.0f Hz"), GaitName(Gait), 1.0 / Dt);
			if (Gait == EMurimHeroGait::Jog)
			{
				CheckFirstSteps(*this, Bench, What);
			}
			CheckStride(*this, Bench, Gait, What);
		}
	}
	return true;
}

/** One isolated corner misses the case where the next turn arrives before the free foot lands. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroWeaveTest, "Murim.Runtime.HeroLegs.RepeatedCuts", GMurimHeroLegsTestFlags)
bool FMurimHeroWeaveTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit)
	{
		return false;
	}
	constexpr FChangeOfDirection Changes[] = {{45.0, 0.20}, {45.0, 0.28}, {45.0, 0.50}, {90.0, 0.21}, {135.0, 0.17}};
	for (const double Dt : GSteps)
	{
		for (const EMurimHeroGait Gait : {EMurimHeroGait::Jog, EMurimHeroGait::Sprint})
		{
			for (const FChangeOfDirection& Change : Changes)
			{
				FLegClearance Least;
				const FString Turn =
				    FString::Printf(TEXT("Alternating +/-%.0f degrees every %.2f s"), Change.AngleDeg, Change.HoldSec);
				ThroughAStride(*this, *Kit, Gait, Dt, Turn, 40.0,
				               [&](FLegsBench& Bench) { Least.Follow(Bench, Gait, Change); });
				const FString What =
				    FString::Printf(TEXT("%s, %s at %.0f Hz, least ankle gap %.1f cm (%.1f sideways), "
				                         "knee gap %.1f, hand room %.1f, speed %.1f, trailing reach %.1f"),
				                    *Turn, GaitName(Gait), 1.0 / Dt, Least.DistanceCm, Least.AnklesCm, Least.KneesCm,
				                    Least.HandsCm, Least.Slowest, Least.TrailingCm);
				AddInfo(What);
				TestTrue(What + TEXT(" keeps the knees apart"), Least.KneesCm > 0.0);
				// The imported sprint reaches 49 cm at this extension. A pivot also carries the foot across the body.
				const double MostCm = Change.AngleDeg < 90.0 ? 51.0 : 55.0;
				TestTrue(What + TEXT(" folds the trailing leg"),
				         Least.TrailingSamples > 0 && Least.TrailingCm <= MostCm);
				if (Change.AngleDeg < 90.0)
				{
					TestTrue(What + TEXT(" keeps each foot on its own side"), Least.AnklesCm > 0.0);
					TestTrue(What + TEXT(" clears the thigh"), Least.HandsCm >= 0.0);
					TestTrue(What + TEXT(" keeps pace"),
					         Least.Slowest >= (Gait == EMurimHeroGait::Sprint ? 589.0 : 379.0));
				}
				else
				{
					// In a pivot both feet can be down as the facing crosses their line.
					TestTrue(What + TEXT(" has room to pivot"), Least.DistanceCm >= 7.0);
					TestEqual(What + TEXT(" releases the pivot support before it falls out of reach"),
					          Least.MissedSupports, 0);
					TestTrue(What + TEXT(" limits hand contact during the pivot"),
					         Least.HandsCm >= -GMostInsideThighCm);
					TestTrue(What + TEXT(" brakes into the reversal"), Least.Slowest < 60.0);
				}
			}
		}
	}
	return true;
}

namespace
{
/** The ball would start over a drop. The search places it on the rim with a higher board under the heel. */
void CheckResetAtPlank(FAutomationTestBase& Test)
{
	FMurimHeroFeet Feet;
	FMurimHeroFeetInput Input;
	Input.Dt = 1.0 / 60.0;
	FMurimHeroScore Score;
	Score.bStanding = true;
	Score.Feet[0].PrintCm = FVector2D(12.0, -10.0);
	Score.Feet[1].PrintCm = FVector2D(-4.0, 10.0);
	FLegsFloor Floor;
	Feet.Step(Input, Score, Floor);
	Feet.Reset();
	Floor.WallCm = 0.0;
	Floor.BehindCm = -90.0;
	Floor.PostAtCm = 1000.0; // A change of floor height only. The post is beyond her path.
	Floor.PostCm = 1.0;
	Floor.PlankCm = -FMurimHeroRig::HeelToBallCm;
	Feet.Step(Input, Score, Floor);
	const FMurimHeroFootGoal& Goal = Feet.Goal(0);
	const double X = Goal.Print.BallCm.X;
	Test.TestTrue(TEXT("Reset brings the ball back onto the ledge above the drop"),
	              Goal.bPlanted && X <= Floor.WallCm &&
	                  Floor.HeightAt(X - FMurimHeroRig::HeelToBallCm) > Goal.Print.BallCm.Z);
	Test.TestTrue(TEXT("The rim placement owns the heel even on the first pose"),
	              Goal.bAtRim && Goal.UnderHeelCm == FMurimHeroFootGoal::NoGround);
}
} // namespace

/** On the bridge the first strike after the turn can put the heel one board higher than the ball. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroHeelOnPlankTest, "Murim.Runtime.HeroLegs.LandsAcrossASeam",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroHeelOnPlankTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit)
	{
		return false;
	}
	CheckResetAtPlank(*this);
	for (const double Dt : GSteps)
	{
		FLegsBench Bench(*Kit, Dt);
		Bench.Floor.PlankCm = 147.0;
		Bench.Run(0.2);
		Bench.Go(0.0, EMurimHeroGait::Sprint);
		Bench.Run(0.28);
		Bench.Go(45.0, EMurimHeroGait::Sprint);
		const FMurimHeroLeg& Leg = Bench.Rig.Legs[0];
		double DeepestCm = 0.0;
		int32 Loaded = 0;
		for (int32 Frame = 0; Frame < FMath::RoundToInt32(0.33 / Dt); ++Frame)
		{
			Bench.Step();
			const FTransform& Foot = Bench.Core.GetPoser().GetComponent()[Leg.Foot];
			const FVector Offset = (Foot.GetRotation() * Leg.FlatFromFoot.Inverse()).RotateVector(Leg.HeelFromAnkle);
			const FVector Heel = Bench.Core.GetInput().ComponentToWorld.TransformPosition(Foot.GetLocation() + Offset);
			const double Board = Bench.Floor.HeightAt(Heel.X);
			const FMurimHeroFootReport Report = Bench.Core.ReportFoot(0);
			if (Board > 0.0 && Report.SoleCm.Z < GNearFloorCm)
			{
				Loaded += Report.bHeld ? 1 : 0;
				DeepestCm = FMath::Max(DeepestCm, Board - Heel.Z);
			}
		}
		const FString What = FString::Printf(TEXT("At %.0f Hz, heel %.2f cm under plank, %d loaded frames across seam"),
		                                     1.0 / Dt, DeepestCm, Loaded);
		AddInfo(What);
		TestTrue(What, Loaded >= 3 && DeepestCm < GMostUnderCm && Bench.WorstDriftCm <= GMostDriftCm);
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSprintStartTurnTest, "Murim.Runtime.HeroLegs.TurnsDuringSprintStart",
                                 GMurimHeroLegsTestFlags)
bool FMurimHeroSprintStartTurnTest::RunTest(const FString&)
{
	const TUniquePtr<FLegsKit> Kit = KitFor(*this);
	if (!Kit)
	{
		return false;
	}
	CheckStartRecovery(*this, *Kit);
	const FMurimHeroRig& Rig = Kit->GetRig();
	const FVector Right = MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetRightVector();
	for (const double Dt : GSteps)
	{
		for (const double Turn : {-45.0, 45.0})
		{
			FLegsBench Bench(*Kit, Dt);
			Bench.Run(0.2);
			Bench.Go(0.0, EMurimHeroGait::Sprint);
			Bench.Run(0.28); // The foot is already on its way to a strike along the old heading.
			Bench.Watch();
			Bench.Go(Turn, EMurimHeroGait::Sprint);
			double WidestCm = 0.0;
			double HeldSec = 0.0;
			double FirstLeftSec = 0.0;
			const int32 Frames = FMath::RoundToInt32(0.65 / Dt);
			for (int32 Frame = 0; Frame < Frames; ++Frame)
			{
				Bench.Step();
				// The first left strike must carry her. Merely pulling the ankle in can miss the landing.
				HeldSec = Bench.Core.GetResult().bPlanted[0] ? HeldSec + Dt : 0.0;
				if (Frame * Dt < 0.35)
				{
					FirstLeftSec = FMath::Max(FirstLeftSec, HeldSec);
				}
				const TArray<FTransform>& Pose = Bench.Core.GetPoser().GetComponent();
				for (const FMurimHeroLeg& Leg : Rig.Legs)
				{
					const FVector Reach = Pose[Leg.Foot].GetLocation() - Pose[Leg.Thigh].GetLocation();
					WidestCm = FMath::Max(WidestCm, FMath::Abs(FVector::DotProduct(Reach, Right)));
				}
			}
			const FString What =
			    FString::Printf(TEXT("Sprint start turning %.0f at %.0f Hz, ankle %.1f cm aside, drift %.2f"), Turn,
			                    1.0 / Dt, WidestCm, Bench.WorstDriftCm);
			AddInfo(What);
			TestTrue(What, WidestCm < GBodyCm && Bench.WorstDriftCm <= GMostDriftCm);
			TestTrue(What + TEXT(" holds the first left strike"), FirstLeftSec >= 0.09);
		}
	}
	return !HasAnyErrors();
}

#endif

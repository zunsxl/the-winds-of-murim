#pragma once

#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Misc/AutomationTest.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentData.h"
#include "Residents/MurimResidentMoveData.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimResidentPlayer.h"
#include "UObject/Package.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#endif
#include "Residents/MurimResidentSubsystem.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

class AMurimDoorActor;

/** Reads finished poses. What a sole does is measured on the bones that will be drawn, not taken from the step model.
 */
namespace MurimResidentFeet
{
double LeafToBody(const AMurimDoorActor& Door, const AMurimResidentActor& Person);
int32 InLeaf(const AMurimDoorActor& Door, const TArray<FVector>& Points);

constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
constexpr double MostSlideCm = 0.2;
constexpr double MostGapCm = 0.3;

/**
 * The coordinator sets this once every person has every clip. Until then a missing clip is only listed, and the ones
 * that exist are held to the full measure.
 */
inline constexpr bool bAllClipsRequired = true;

struct FFeetWatch
{
	const AMurimResidentActor& Person;
	FMurimResidentRig Rig;
	FVector Held[2];
	FQuat Turned[2];
	bool bHeld[2] = {};
	double SlideCm = 0.0;
	double TwistDeg = 0.0;
	double GapCm = 0.0;    // Between a planted sole and the ground it was given
	double PopCm = 0.0;    // Most that a foot moves in one frame, at 60 a second
	double KneeCm = 1.0e9; // How far the knee stays ahead of the line from hip to ankle
	int32 Plants = 0;
	int32 WalkingPlants[2] = {};
	int32 Unsupported = 0;
	int32 NoFoot = 0;
	FVector WasAnkle[2];
	bool bRan = false;
	FString Worst; // What the leg was doing at the worst slide or gap
	double WorstCm = 0.1;
	FString Fastest;

	explicit FFeetWatch(const AMurimResidentActor& InPerson) : Person(InPerson)
	{
		const FMurimResidentSpec& Who = Person.GetResident();
		const UAnimSequence* Stance = LoadObject<UAnimSequence>(nullptr, *FMurimResidentData::StancePath(Who));
		const UAnimSequence* Walk = LoadObject<UAnimSequence>(nullptr, *FMurimResidentData::WalkPath(Who));
		const USkeletalMesh* Mesh = Person.GetMesh()->GetSkeletalMeshAsset();
		if (Stance && Walk && Mesh && Rig.Read(*Mesh, *Stance, Who.Id))
		{
			for (int32 Side = 0; Side < 2; ++Side)
			{
				const int32 Foot =
				    Walk->GetSkeleton()->GetReferenceSkeleton().FindBoneIndex(Side ? TEXT("foot_r") : TEXT("foot_l"));
				Rig.FitHeel(Side,
				            FMurimResidentRig::SampleJoint(*Walk, Foot, Side ? 0.5 * Walk->GetPlayLength() : 0.0));
			}
		}
	}

	FTransform Bone(int32 Side, FMurimResidentRig::EJoint Joint) const
	{
		return Person.GetMesh()->GetBoneTransform(Rig.JointOf(Side, Joint), FTransform::Identity);
	}

	/** The joint as it would stand on level ground, so that a sole flat on a slope does not count as toes in the air.
	 */
	FTransform Level(int32 Side, const FMurimResidentFootPose& Asked, const FTransform& Joint) const
	{
		const FTransform& Component = Person.GetMesh()->GetComponentTransform();
		const FVector Ground = Component.InverseTransformPosition(Asked.Print.PlaceCm);
		const FVector Ahead = Component.InverseTransformVectorNoScale(
		    FRotator(0.0, Asked.Print.YawDeg + Rig.GetShoe(Side).AheadDeg, 0.0).Vector());
		const FQuat Back(FVector::ZAxisVector ^ Ahead, FMath::DegreesToRadians(Asked.SlopeDeg));
		return FTransform(Back * Joint.GetRotation(), Ground + Back.RotateVector(Joint.GetLocation() - Ground));
	}

	void Sample(double Dt)
	{
		const FTransform& Component = Person.GetMesh()->GetComponentTransform();
		const FMurimResidentPlayer& Player = Person.GetAnim()->GetPlayer();
		const bool bWalking = MurimResidentMoves::IsGait(Person.GetMoves().GetClip());
		int32 Down = 0;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FMurimResidentFootPose& Asked = Player.GetSteps().GetFoot(Side);
			const FTransform Foot = Level(Side, Asked, Bone(Side, FMurimResidentRig::Foot));
			const FTransform Ball = Level(Side, Asked, Bone(Side, FMurimResidentRig::Ball));
			const FMurimResidentSole Sole = Rig.ReadSole(Side, Foot, Ball);
			// The copied residents have different heights. Transform lift as well as the horizontal
			// contact before comparing with the world-space tread.
			const FVector Body(-Sole.Print.PlaceCm.Y, Sole.Print.PlaceCm.X, Sole.LiftCm);
			const FVector World = Component.TransformPosition(Body);
			const FQuat Turn = FRotator(0.0, Component.Rotator().Yaw + Sole.Print.YawDeg, 0.0).Quaternion();
			const bool bPlanted = Asked.bPlanted && Asked.Weight >= 1.0;
			Down += bPlanted ? 1 : 0;
			if (bPlanted && bHeld[Side])
			{
				WalkingPlants[Side] += bWalking ? 1 : 0;
				SlideCm = FMath::Max(SlideCm, FVector::Dist2D(World, Held[Side]));
				TwistDeg = FMath::Max(TwistDeg, FMath::RadiansToDegrees(Turn.AngularDistance(Turned[Side])));
			}
			else if (bPlanted)
			{
				Held[Side] = World;
				Turned[Side] = Turn;
				++Plants;
			}
			bHeld[Side] = bPlanted;
			const double Gap = FMath::Abs(World.Z - Asked.Print.PlaceCm.Z);
			if (bPlanted && FMath::Abs(Asked.LiftCm) < 0.01)
			{
				GapCm = FMath::Max(GapCm, Gap);
			}
			const double Bad = bPlanted ? FMath::Max(FVector::Dist2D(World, Held[Side]), Gap) : 0.0;
			if (Bad > WorstCm)
			{
				WorstCm = Bad;
				Describe(Side, Foot, Sole);
			}
			const FVector Ankle = Component.TransformPosition(Foot.GetLocation());
			if (bRan)
			{
				const double Pop = FVector::Dist(Ankle, WasAnkle[Side]) / (60.0 * Dt);
				if (Pop > FMath::Max(PopCm, 9.0))
				{
					Describe(Side, Foot, Sole);
					Fastest = FString::Printf(TEXT("%.1f in %s at share %.2f by %s, planted %d, "), Pop,
					                          MurimResidentMoves::NameOf(Player.GetMove()), Player.GetGaitShare(),
					                          *(Ankle - WasAnkle[Side]).ToString(), bPlanted) +
					          Worst;
				}
				PopCm = FMath::Max(PopCm, Pop);
			}
			WasAnkle[Side] = Ankle;
			WatchKnee(Side, Bone(Side, FMurimResidentRig::Foot), Sole, Asked);
		}
		NoFoot += Down == 0 ? 1 : 0;
		Unsupported += bWalking && Down == 0 ? 1 : 0;
		bRan = true;
	}

	void Describe(int32 Side, const FTransform& Foot, const FMurimResidentSole& Sole)
	{
		const FMurimResidentStepModel& Steps = Person.GetAnim()->GetPlayer().GetSteps();
		const FMurimResidentFootPose& Asked = Steps.GetFoot(Side);
		const FVector Hip = Bone(Side, FMurimResidentRig::Thigh).GetLocation();
		Worst = FString::Printf(
		    TEXT("%s side %d bad %.2f, asked z %.2f slope %.1f pitch %.1f lift %.2f, body z %.2f, drawn lift %.2f "
		         "pitch %.1f, hip to ankle %.2f of %.2f, shift %s, other z %.2f"),
		    MurimResidentMoves::NameOf(Person.GetAnim()->GetMove()), Side, WorstCm, Asked.Print.PlaceCm.Z,
		    Asked.SlopeDeg, Asked.PitchDeg, Asked.LiftCm, Person.GetActorLocation().Z, Sole.LiftCm, Sole.PitchDeg,
		    FVector::Dist(Hip, Foot.GetLocation()), Rig.GetShoe(Side).LegCm, *Steps.GetBodyShiftCm().ToString(),
		    Steps.GetFoot(1 - Side).Print.PlaceCm.Z);
	}

	void WatchKnee(int32 Side, const FTransform& Foot, const FMurimResidentSole& Sole,
	               const FMurimResidentFootPose& Asked)
	{
		if (Asked.Weight < 1.0)
		{
			return;
		}
		const FVector Hip = Bone(Side, FMurimResidentRig::Thigh).GetLocation();
		const FVector Knee = Bone(Side, FMurimResidentRig::Calf).GetLocation();
		const FVector Line = Foot.GetLocation() - Hip;
		const FVector Off = Knee - Hip - Line * (((Knee - Hip) | Line) / Line.SizeSquared());
		// Not from ankle to ball: with the heel up on a way down that line points past the vertical and turns round.
		const FVector Toe = Person.GetMesh()->GetComponentTransform().InverseTransformVectorNoScale(
		    FRotator(0.0, Asked.Print.YawDeg + Rig.GetShoe(Side).AheadDeg, 0.0).Vector());
		const double Ahead = Off | Toe;
		if (Ahead < FMath::Min(KneeCm, -0.3))
		{
			Describe(Side, Foot, Sole);
			Worst = FString::Printf(TEXT("KNEE %.2f in %s, "), Ahead,
			                        MurimResidentMoves::NameOf(Person.GetAnim()->GetMove())) +
			        Worst;
		}
		KneeCm = FMath::Min(KneeCm, Ahead);
	}

	void Check(FAutomationTestBase& Test, const FString& What, double MostPopCm = 9.0) const
	{
		if (!Worst.IsEmpty() && (SlideCm > MostSlideCm || GapCm > MostGapCm || KneeCm < -0.3))
		{
			Test.AddInfo(TEXT("WORST ") + What + TEXT(" ") + Worst);
		}
		const FString Who = FMurimResidentsConfig::NameOf(Person.GetResident().Id) + TEXT(" ") + What;
		Test.TestTrue(
		    FString::Printf(TEXT("%s: %d plants slide %.4f cm and twist %.4f deg"), *Who, Plants, SlideCm, TwistDeg),
		    bRan && Rig.IsReady() && SlideCm <= MostSlideCm && TwistDeg <= 0.2);
		Test.TestTrue(FString::Printf(TEXT("%s: planted soles are %.3f cm off the ground"), *Who, GapCm),
		              GapCm <= MostGapCm);
		Test.TestTrue(FString::Printf(TEXT("%s: a knee bends %.2f cm to the back"), *Who, -KneeCm), KneeCm > -0.3);
		if (PopCm > MostPopCm)
		{
			Test.AddInfo(TEXT("WORST FAST ") + What + TEXT(" ") + Fastest);
		}
		Test.TestTrue(FString::Printf(TEXT("%s: a foot jumps %.2f cm"), *Who, PopCm), PopCm <= MostPopCm);
	}
};

/** Everybody on the same empty floor, one after the other. The others wait at their places in the city, far below. */
struct FStage
{
	FMurimScopedTestWorld Street;
	UMurimResidentSubsystem* Cast = nullptr;
	UMurimResidentMoveSubsystem* Bodies = nullptr;
	UStaticMesh* Block = nullptr; // The floor's component keeps it
	const FVector Middle{0.0, 0.0, 9000.0};

	bool Start(FAutomationTestBase& Test)
	{
		Cast = Street.World ? Street.World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
		Bodies = Street.World ? Street.World->GetSubsystem<UMurimResidentMoveSubsystem>() : nullptr;
		if (!Test.TestTrue(TEXT("Subsystems"), Cast && Bodies))
		{
			return false;
		}
		Cast->SummonCast();
		Cast->FinishCast();
		// Feet only trust what belongs to the city, and that goes by the folder of a mesh.
		UPackage* Folder = CreatePackage(TEXT("/Temp/Shuangjin/Meshes/SM_TestBlock"));
		Block = DuplicateObject<UStaticMesh>(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")),
		                                     Folder, TEXT("SM_TestBlock"));
#if WITH_EDITOR
		FStaticMeshCompilingManager::Get().FinishAllCompilation();
#endif
		Put(Middle - FVector(0.0, 0.0, 50.0), FVector(3000.0, 3000.0, 100.0));
		return Test.TestEqual(TEXT("All imported residents"), Cast->CountResidents(), FMurimResidentsConfig::CastSize);
	}

	/** A block of the city's own kind. */
	AActor* Put(const FVector& Centre, const FVector& Size) const
	{
		AActor* Holder = Street.World->SpawnActor<AActor>();
		auto* Piece = NewObject<UStaticMeshComponent>(Holder);
		Piece->SetMobility(EComponentMobility::Movable);
		Piece->SetStaticMesh(Block);
		Piece->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Piece->SetCollisionObjectType(ECC_WorldStatic);
		Piece->SetCollisionResponseToAllChannels(ECR_Block);
		Holder->SetRootComponent(Piece);
		Piece->SetWorldScale3D(Size / 100.0);
		Piece->SetWorldLocation(Centre);
		Piece->RegisterComponent();
		return Holder;
	}

	/** Alone on the floor in the stance, with nothing left over from before. */
	void Stand(AMurimResidentActor& Person) const
	{
		Bodies->ForgetAll();
		for (AMurimResidentActor* Other : Cast->GetResidents())
		{
			const FMurimResidentSpec& Home = Other->GetResident();
			Other->SetActorLocation(Other == &Person ? Middle : FVector(Home.FeetCm.X, Home.FeetCm.Y, Home.FeetCm.Z));
		}
		Person.SetActorRotation(FRotator::ZeroRotator);
		Person.ResetMoves();
		Person.GetMesh()->TickAnimation(1.0f / 30.0f, false);
		Person.GetMesh()->RefreshBoneTransforms();
	}

	/** One frame of one person as the game has it: the body moves, then the pose sees where it stands. */
	static void Pose(AMurimResidentActor& Person, FFeetWatch& Watch, double Dt)
	{
		Person.GetMesh()->TickAnimation(static_cast<float>(Dt), false);
		Person.GetMesh()->RefreshBoneTransforms();
		Watch.Sample(Dt);
	}

	void Run(AMurimResidentActor& Person, FFeetWatch& Watch, double Seconds, double Dt) const
	{
		for (int32 Frame = 0; Frame < FMath::CeilToInt32(Seconds / Dt); ++Frame)
		{
			Bodies->Step(Dt);
			Pose(Person, Watch, Dt);
		}
	}

	/** Returns the clip that played to the end. Starts, goes on and stops, on a line or with a turn rate, easing as the
	 * walks in the city do. */
	EMurimResidentMove March(AMurimResidentActor& Person, FFeetWatch& Watch, double Cm, double TurnDegPerSec,
	                         double Dt) const
	{
		constexpr double Ease = 280.0;
		const double Pace = Person.GetPaceCmPerSec(false);
		double Speed = 0.0;
		double Left = Cm;
		while (Left > 0.0)
		{
			Speed = FMath::Max(10.0, FMath::Min3(Speed + Ease * Dt, Pace, FMath::Sqrt(2.0 * Ease * Left)));
			const double By = FMath::Min(Left, Speed * Dt);
			Left -= By;
			Person.SetActorRotation(FRotator(0.0, Person.GetActorRotation().Yaw + TurnDegPerSec * Dt, 0.0));
			Person.SetActorLocation(Person.GetActorLocation() + Person.GetActorForwardVector() * By);
			Person.SetWalkingSpeed(By / Dt);
			Person.SetWayAhead(Left < 160.0 ? Left : -1.0, 0.0);
			Bodies->Step(Dt);
			Pose(Person, Watch, Dt);
		}
		const EMurimResidentMove Played = Person.GetAnim()->GetMove();
		Person.SetWalkingSpeed(0.0);
		Person.SetWayAhead(0.0, 0.0);
		return Played;
	}
};

using EMove = EMurimResidentMove;

/** Movements asked for as the game asks, with whatever each one needs to have in hand and what it has to refuse. */
struct FOrders
{
	FStage Stage;
	AMurimResidentActor* Person = nullptr;
	TUniquePtr<FFeetWatch> Watch;

	void Take(AMurimResidentActor* Who)
	{
		Person = Who;
		Stage.Stand(*Person);
		Watch = MakeUnique<FFeetWatch>(*Person);
	}
	void Run(double Seconds)
	{
		Stage.Run(*Person, *Watch, Seconds, 1.0 / 30.0);
	}
	/** Until the move plays and everything before it is over. Adds up what the body is moved by while its feet belong
	 * to a clip. */
	bool Until(EMove Goal, double MostSec = 25.0)
	{
		for (double Now = 0.0; Now < MostSec; Now += 1.0 / 30.0)
		{
			const FVector Was = Person->GetActorLocation();
			const bool bHeld = Person->GetMoves().HoldsStill();
			Run(1.0 / 30.0);
			Dragged +=
			    bHeld && Person->GetMoves().HoldsStill() ? FVector::Dist2D(Was, Person->GetActorLocation()) : 0.0;
			if (Person->GetMoves().GetMove() == Goal && !Person->GetMoves().IsBusy())
			{
				Run(0.6);
				return true;
			}
		}
		return false;
	}
	/** In sight, on its joint and no further from the hand than its own size. */
	bool Holds(EMurimResidentThing Thing, const TCHAR* Hand) const
	{
		const UStaticMeshComponent* Piece = Person->GetThing(Thing);
		return Piece && Piece->IsVisible() && Piece->GetAttachParent() == Person->GetMesh() &&
		       FMath::Sqrt(Piece->Bounds.GetBox().ComputeSquaredDistanceToPoint(
		           Person->GetMesh()->GetBoneLocation(Hand))) < 15.0;
	}
	double Dragged = 0.0;
};
} // namespace MurimResidentFeet

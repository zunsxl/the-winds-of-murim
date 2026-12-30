#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Misc/AutomationTest.h"
#include "Residents/MurimResidentActor.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentData.h"
#include "Residents/MurimResidentSubsystem.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

namespace MurimResidentWalk
{
constexpr float FrameSec = 1.f / 60.f;
const FName Left(TEXT("foot_l"));
const FName Right(TEXT("foot_r"));

void Pose(AMurimResidentActor& Person, double CyclesPerSec)
{
	const double Speed = Person.GetWalkCycleCm() * CyclesPerSec;
	Person.SetActorLocation(Person.GetActorLocation() + Person.GetActorForwardVector() * (Speed * FrameSec));
	Person.SetWalkingSpeed(Speed);
	Person.GetMesh()->TickAnimation(FrameSec, false);
	Person.GetMesh()->RefreshBoneTransforms();
}

/** Measure the finished ankle, including the motion of the body in the world. */
struct FStep
{
	FName Joint;
	FVector Start;
	FVector Previous;
	FBox Sweep{ForceInit};
	int32 Planted = 0;

	FStep(const USkeletalMeshComponent& Mesh, FName Foot)
	    : Joint(Foot), Start(Mesh.GetBoneLocation(Foot, EBoneSpaces::ComponentSpace)),
	      Previous(Mesh.GetBoneLocation(Foot))
	{
	}

	void Sample(const USkeletalMeshComponent& Mesh)
	{
		const FVector Here = Mesh.GetBoneLocation(Joint);
		Planted += FVector::Dist(Here, Previous) < 0.2 ? 1 : 0;
		Previous = Here;
		Sweep += Mesh.GetBoneLocation(Joint, EBoneSpaces::ComponentSpace);
	}

	void Check(FAutomationTestBase& Test, const AMurimResidentActor& Person, const FString& Who) const
	{
		const FVector Range = Sweep.GetSize();
		const FVector End = Person.GetMesh()->GetBoneLocation(Joint, EBoneSpaces::ComponentSpace);
		Test.TestTrue(FString::Printf(TEXT("%s %s swings %.1f cm, lifts %.1f cm and plants for %d frames"), *Who,
		                              *Joint.ToString(), Range.Y, Range.Z, Planted),
		              Range.Y > 0.4 * Person.GetWalkCycleCm() && Range.Z > 6.0 && Planted >= 8);
		Test.TestTrue(Who + TEXT(" one cycle by distance despite the speed change"), End.Equals(Start, 0.1));
	}
};

void CheckPause(FAutomationTestBase& Test, AMurimResidentActor& Person)
{
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	Mesh.VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Mesh.bEnableUpdateRateOptimizations = false;
	const auto Tick = [&Mesh]()
	{
		++GFrameCounter;
		Mesh.TickComponent(FrameSec, LEVELTICK_All, nullptr);
	};
	const FVector Ankle = Mesh.GetBoneLocation(Left);
	const FVector Eyes = Person.GetEyesCm();
	Person.SetHeld(true);
	for (int32 Frame = 0; Frame < 20; ++Frame)
	{
		Tick();
	}
	Test.TestTrue(TEXT("T-ENG-67 pause holds foot and eyes together"),
	              Ankle.Equals(Mesh.GetBoneLocation(Left), 0.001) && Eyes.Equals(Person.GetEyesCm(), 0.001));
	Person.SetHeld(false);
	for (int32 Frame = 0; Frame < 6; ++Frame)
	{
		Tick();
	}
	Test.TestTrue(TEXT("T-ENG-67 resumed step"), FVector::Dist(Ankle, Mesh.GetBoneLocation(Left)) > 1.0);
}

void CheckStop(FAutomationTestBase& Test, AMurimResidentActor& Person, const FString& Who, const FVector& Stance,
               const FTransform& Before)
{
	USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const UStaticMeshComponent* Contact = Person.FindComponentByClass<UStaticMeshComponent>();
	const TArray<float> Original = Contact ? Contact->GetCustomPrimitiveData().Data : TArray<float>();
	Test.TestTrue(Who + TEXT(" no stance mark during the walk"), !Contact || !Contact->IsVisible());
	const FRotator Facing(0.0, Before.Rotator().Yaw + 90.0, 0.0);
	Person.SetActorLocationAndRotation(Person.GetActorLocation() + FVector(0, 0, 17), Facing);
	Pose(Person, 0.0);
	Test.TestTrue(Who + TEXT(" the first stopped frame still blends"),
	              !Person.GetAnim()->IsStanding() && (!Contact || !Contact->IsVisible()));
	// No further movement requests. The animation alone must restore the marks.
	for (int32 Frame = 0; Frame < 15; ++Frame)
	{
		Mesh.TickAnimation(FrameSec, false);
		Mesh.RefreshBoneTransforms();
	}
	Test.TestTrue(Who + TEXT(" returns to the original foot pose"),
	              Person.GetAnim()->IsStanding() &&
	                  Mesh.GetBoneLocation(Left, EBoneSpaces::ComponentSpace).Equals(Stance, 0.5));
	if (Contact && Test.TestTrue(Who + TEXT(" stance contact returns"), Contact->IsVisible() && Original.Num() >= 12))
	{
		const TArray<float>& Now = Contact->GetCustomPrimitiveData().Data;
		for (int32 Slot : {0, 2, 5, 7})
		{
			const FVector Old(Original[Slot], Original[Slot + 1], Original[10]);
			const FVector Moved = Person.GetActorTransform().TransformPosition(Before.InverseTransformPosition(Old));
			Test.TestTrue(Who + TEXT(" shoe contact moves and turns with the new stance"),
			              Now.Num() >= 12 && FVector(Now[Slot], Now[Slot + 1], Now[10]).Equals(Moved, 0.02));
		}
	}
}

void CheckWalker(FAutomationTestBase& Test, AMurimResidentActor& Person)
{
	const int32 Id = Person.GetResident().Id;
	const FString Who = TEXT("T-ENG-67 ") + FMurimResidentsConfig::NameOf(Id);
	const double Cycle = Person.GetWalkCycleCm();
	if (!Test.TestTrue(FString::Printf(TEXT("%s walk cycle %.2f cm"), *Who, Cycle), Cycle > 55.0 && Cycle < 105.0))
	{
		return;
	}
	const USkeletalMeshComponent& Mesh = *Person.GetMesh();
	const FVector Stance = Mesh.GetBoneLocation(Left, EBoneSpaces::ComponentSpace);
	const FTransform Before = Person.GetActorTransform();
	const double Yaw = Person.GetActorRotation().Yaw + Person.GetAnim()->GetFace().StanceYawDeg;
	Person.GetAnim()->LookAt(Person.GetEyesCm() + FRotator(0.0, Yaw, 0.0).Vector() * 600.0);
	for (int32 Frame = 0; Frame < 30; ++Frame)
	{
		Pose(Person, 1.0);
	}
	FStep L(Mesh, Left);
	FStep R(Mesh, Right);
	for (int32 Frame = 0; Frame < 60; ++Frame)
	{
		Pose(Person, Frame < 30 ? 1.2 : 0.8);
		L.Sample(Mesh);
		R.Sample(Mesh);
	}
	L.Check(Test, Person, Who);
	R.Check(Test, Person, Who);
	Test.TestTrue(Who + TEXT(" keeps looking during the walk"),
	              Person.GetAnim()->GetFace().bPosed && Person.GetAnim()->GetGaze().bFollowsTarget);
	if (Id == 1)
	{
		CheckPause(Test, Person);
	}

	CheckStop(Test, Person, Who, Stance, Before);
}
} // namespace MurimResidentWalk

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentWalkTest, "MurimGame.Runtime.Residents.T_ENG_67_Walk",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                     EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter)
bool FMurimResidentWalkTest::RunTest(const FString&)
{
	FMurimScopedTestWorld Street;
	UMurimResidentSubsystem* People = Street.World ? Street.World->GetSubsystem<UMurimResidentSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("T-ENG-67 cast"), People))
	{
		return false;
	}
	People->SummonCast();
	People->FinishCast();
	if (!TestEqual(TEXT("T-ENG-67 all imported residents"), People->CountResidents(), FMurimResidentsConfig::CastSize))
	{
		return false;
	}
	int32 Contacts = 0;
	for (AMurimResidentActor* Person : People->GetResidents())
	{
		Contacts += Person->FindComponentByClass<UStaticMeshComponent>() ? 1 : 0;
		MurimResidentWalk::CheckWalker(*this, *Person);
	}
	TestEqual(TEXT("T-ENG-67 all six workroom contacts"), Contacts, 6);

	AMurimResidentActor* First = People->FindResident(1);
	const AMurimResidentActor* Other = People->FindResident(2);
	if (First && Other)
	{
		const FMurimResidentSpec& One = First->GetResident();
		UAnimSequence* Idle = LoadObject<UAnimSequence>(nullptr, *FMurimResidentData::StancePath(One));
		UAnimSequence* Wrong = LoadObject<UAnimSequence>(nullptr, *FMurimResidentData::WalkPath(Other->GetResident()));
		for (UAnimSequence* Clip : TArray<UAnimSequence*>{nullptr, Wrong})
		{
			AMurimResidentActor* StandIn = Street.World->SpawnActor<AMurimResidentActor>();
			StandIn->Become(One, First->GetMesh()->GetSkeletalMeshAsset(), Idle, Clip);
			StandIn->SetWalkingSpeed(100.0);
			TestTrue(TEXT("T-ENG-67 absent or wrong walk leaves the stance and face available"),
			         Idle && Wrong && StandIn->GetWalkCycleCm() == 0.0 && StandIn->GetAnim()->IsStanding() &&
			             StandIn->GetAnim()->GetFace().bPosed);
		}
	}
	return !HasAnyErrors();
}

#endif

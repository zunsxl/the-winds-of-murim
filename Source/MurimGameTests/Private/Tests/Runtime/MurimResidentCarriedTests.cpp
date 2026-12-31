#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Animation/AnimSequence.h"
#include "Tests/Runtime/MurimResidentTestFeet.h"

namespace MurimResidentFeet
{
/** What the joints that only clips move have been seen to do. */
struct FCarried
{
	int32 Checked = 0;
	int32 Cloth = 0;
	int32 Moved = 0; // Of the cloth, away from where it rests
	double Worst = 0.0;

	/** Compares each of them, from its parent, with the clip that plays alone. */
	bool Read(const AMurimResidentActor& Person)
	{
		const auto& Layers = Person.GetAnim()->GetPlayer().GetOutcome().Layers;
		if (Layers.Num() != 1 || !Layers[0].Sequence)
		{
			return false;
		}
		const UAnimSequence& Clip = *Layers[0].Sequence;
		const FReferenceSkeleton& Known = Clip.GetSkeleton()->GetReferenceSkeleton();
		const USkeletalMeshComponent& Mesh = *Person.GetMesh();
		const FReferenceSkeleton& Joints = Mesh.GetSkeletalMeshAsset()->GetRefSkeleton();
		for (int32 Joint = 0; Joint < Joints.GetNum(); ++Joint)
		{
			const FString Name = Joints.GetBoneName(Joint).ToString();
			const int32 Up = Joints.GetParentIndex(Joint);
			const int32 InClip = Known.FindBoneIndex(Joints.GetBoneName(Joint));
			const bool bCloth = Name.StartsWith(TEXT("cloth_"));
			const bool bTwist = Name.StartsWith(TEXT("thigh_twist")) || Name.StartsWith(TEXT("calf_twist"));
			if (Up == INDEX_NONE || !(bCloth || bTwist))
			{
				continue;
			}
			if (InClip == INDEX_NONE)
			{
				return false;
			}
			const FTransform Rest = Known.GetRefBonePose()[InClip];
			FTransform Local = Rest;
			Clip.GetBoneTransform(Local, FSkeletonPoseBoneIndex(InClip), FAnimExtractContext(Layers[0].Sec), false);
			const FTransform Drawn = Mesh.GetBoneTransform(Joint, FTransform::Identity)
			                             .GetRelativeTransform(Mesh.GetBoneTransform(Up, FTransform::Identity));
			Worst = FMath::Max3(Worst, FVector::Dist(Local.GetLocation(), Drawn.GetLocation()),
			                    FMath::RadiansToDegrees(Local.GetRotation().AngularDistance(Drawn.GetRotation())));
			++Checked;
			Cloth += bCloth ? 1 : 0;
			Moved += bCloth && FVector::Dist(Rest.GetLocation(), Drawn.GetLocation()) > 0.1 ? 1 : 0;
		}
		return true;
	}
};
} // namespace MurimResidentFeet

/** Joints that only the clips move, such as twists and cloth, keep to their parent whatever feet and hands do. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimResidentCarriedTest, "MurimGame.Runtime.Residents.T_ENG_89_CarriedJoints",
                                 MurimResidentFeet::Flags)
bool FMurimResidentCarriedTest::RunTest(const FString&)
{
	using namespace MurimResidentFeet;
	FOrders Game;
	if (!Game.Stage.Start(*this))
	{
		return false;
	}
	UMurimResidentMoveSubsystem& Bodies = *Game.Stage.Bodies;
	FCarried All;
	for (AMurimResidentActor* Person : Game.Stage.Cast->GetResidents())
	{
		const FString Who = FString::Printf(TEXT("T-ENG-89 %d"), Person->GetResident().Id);
		FCarried Bends;
		for (const EMove Move : {EMove::Idle, EMove::Sit, EMove::PickUp})
		{
			Game.Take(Person);
			if (Move == EMove::Sit)
			{
				const FTransform Stool(FRotator::ZeroRotator, Game.Stage.Middle - FVector(75.0, 0.0, 0.0));
				TestTrue(Who + TEXT(" sits"), Bodies.SitAt(Person, Stool) && Game.Until(EMove::Sit));
			}
			else if (Move == EMove::PickUp)
			{
				// Down at the bundle, in the middle of the clip.
				bool bDown = Bodies.PickUp(Person);
				const double Half = 0.45 * Person->GetAnim()->GetLengthSec(EMove::PickUp);
				for (double Now = 0.0; Now < 20.0 && !(Person->GetMoves().GetMove() == EMove::PickUp &&
				                                       Person->GetMoves().GetSeconds() >= Half);
				     Now += 1.0 / 30.0)
				{
					Game.Run(1.0 / 30.0);
				}
				bDown &= Person->GetMoves().GetMove() == EMove::PickUp;
				TestTrue(Who + TEXT(" bends for the bundle"), bDown);
			}
			// The body leans, and the legs, whose feet stay, do something that no clip knows of.
			Person->GetAnim()->SetSway(FVector(6.0, 4.0, 0.0), 0.1);
			Game.Run(Move == EMove::PickUp ? 0.1 : 0.6);
			const FMurimResidentStepModel& Steps = Person->GetAnim()->GetPlayer().GetSteps();
			TestTrue(Who + TEXT(" leans over a planted foot"),
			         Person->GetAnim()->GetSway().Size() > 2.0 &&
			             (Steps.GetFoot(0).bPlanted || Steps.GetFoot(1).bPlanted));
			FCarried& Into = Move == EMove::Idle ? All : Bends;
			TestTrue(FString::Printf(TEXT("%s plays %s alone, with every joint in the skeleton"), *Who,
			                         MurimResidentMoves::NameOf(Move)),
			         Into.Read(*Person));
		}
		TestTrue(FString::Printf(TEXT("%s has cloth joints and %d of them move as the body bends"), *Who, Bends.Moved),
		         Bends.Cloth > 0 && Bends.Moved > 0);
		All.Checked += Bends.Checked;
		All.Cloth += Bends.Cloth;
		All.Moved += Bends.Moved;
		All.Worst = FMath::Max(All.Worst, Bends.Worst);
	}
	const FString Sum =
	    FString::Printf(TEXT("T-ENG-89 %d joints read, %d of cloth, %d of them moved, within %.4f of the clip"),
	                    All.Checked, All.Cloth, All.Moved, All.Worst);
	TestTrue(Sum, All.Checked > 0 && All.Worst < 0.05);
	AddInfo(Sum);
	return !HasAnyErrors();
}

#endif

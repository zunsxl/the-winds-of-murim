#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "MurimResidentRoutineModel.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Residents/MurimResidentAnimInstance.h"
#include "Residents/MurimResidentLaneSubsystem.h"
#include "Residents/MurimResidentMaterial.h"
#include "Residents/MurimResidentMoveSubsystem.h"
#include "Residents/MurimRoutineData.h"
#include "StaticMeshResources.h"
#include "Tests/Runtime/MurimResidentTestFeet.h"
#include "Tests/Runtime/MurimResidentTestWalk.h"

namespace MurimLaneFollow
{
using EMove = EMurimResidentMove;
using ETask = EMurimLaneTask;
using EPlace = EMurimLanePlace;
constexpr int32 People[] = {17, 19, 170, 173, 174};

TArray<FVector3f> Skin(USkeletalMeshComponent& Mesh)
{
	const auto& Lod = Mesh.GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
	TArray<FMatrix44f> Joints;
	Mesh.CacheRefToLocalMatrices(Joints);
	TArray<FVector3f> Points;
	USkeletalMeshComponent::ComputeSkinnedPositions(&Mesh, Points, Joints, Lod, *Lod.GetSkinWeightVertexBuffer());
	return Points;
}

// Bed-local coordinates in cm, measured against the rendered linen. The grower sleeps sitting up.
void CheckBeds(FAutomationTestBase& Test, const UInstancedStaticMeshComponent* Covers, UMurimResidentSubsystem& Cast)
{
	if (!Test.TestTrue(TEXT("Four visible, non-blocking pairs of pad and bolster"),
	                   Covers && Covers->IsRegistered() && Covers->IsVisible() && !Covers->GetOwner()->IsHidden() &&
	                       Covers->GetStaticMesh() && Covers->GetInstanceCount() == 8 && !Covers->IsCollisionEnabled()))
	{
		return;
	}
	for (int32 Index = 0; Index < 4; ++Index)
	{
		const int32 Id = People[Index + 1];
		FTransform Sheet, Pillow;
		if (!Test.TestTrue(TEXT("Pad and bolster in the world"),
		                   Covers->GetInstanceTransform(2 * Index, Sheet, true) &&
		                       Covers->GetInstanceTransform(2 * Index + 1, Pillow, true)))
		{
			return;
		}
		const FTransform Bed(Sheet.GetRotation(), Sheet.TransformPositionNoScale(FVector(-11.5, -1, -46)));
		const FVector Top = Bed.InverseTransformPosition(Pillow.TransformPosition(FVector(0, 0, 14.7)));
		auto& Mesh = *Cast.FindResident(Id)->GetMesh();
		double Head = MAX_dbl;
		double Extent = 0.0;
		for (const FVector3f& Point : Skin(Mesh))
		{
			const FVector Local =
			    Bed.InverseTransformPosition(Mesh.GetComponentTransform().TransformPosition(FVector(Point)));
			if (Local.X < -75 && FMath::Abs(Local.Y) < 23)
			{
				Head = FMath::Min(Head, Local.Z);
			}
			if (Local.Z < 72)
			{
				Extent = FMath::Max(Extent, FMath::Abs(Local.X));
			}
		}
		Test.TestTrue(*FString::Printf(TEXT("%d between the end boards (%.1f cm)"), Id, Extent), Extent < 97.25);
		Test.TestTrue(*FString::Printf(TEXT("%d at the bolster (%.1f vs %.1f cm)"), Id, Head, Top.Z),
		              FMath::Abs(Top.X + 82) < 0.1 && FMath::Abs(Top.Y) < 0.1 && FMath::Abs(Head - Top.Z) < 2.5);
	}
}

// Sample the actual shoes near each ankle, including the catalogue height and the seat adjustment.
void CheckShoes(FAutomationTestBase& Test, AMurimResidentActor& Person)
{
	auto& Mesh = *Person.GetMesh();
	const FVector Ankles[] = {Mesh.GetBoneLocation(TEXT("foot_l")), Mesh.GetBoneLocation(TEXT("foot_r"))};
	double Gap[] = {MAX_dbl, MAX_dbl};
	for (const FVector3f& Point : Skin(Mesh))
	{
		const FVector Here = Mesh.GetComponentTransform().TransformPosition(FVector(Point));
		const int32 Side = FVector::DistSquared2D(Here, Ankles[0]) < FVector::DistSquared2D(Here, Ankles[1]) ? 0 : 1;
		if (FVector::DistSquared2D(Here, Ankles[Side]) < 20.0 * 20.0)
		{
			Gap[Side] = FMath::Min(Gap[Side], Here.Z - Person.GetActorLocation().Z);
		}
	}
	Test.AddInfo(
	    FString::Printf(TEXT("Seated shoes %d at %.2f and %.2f cm"), Person.GetPopulationId(), Gap[0], Gap[1]));
	Test.TestTrue(TEXT("Soles on the floor"), FMath::Abs(Gap[0]) < 2.0 && FMath::Abs(Gap[1]) < 2.0);
}

/** Gear taken out of the skinned mesh by the material is now on the floor. Match the cuts by
 * their shared bind positions, to a tenth of a millimetre. */
FIntVector BindKey(const FVector3f& P)
{
	return FIntVector(FMath::RoundToInt(P.X * 100), FMath::RoundToInt(P.Y * 100), FMath::RoundToInt(P.Z * 100));
}

void AddCut(TSet<FIntVector>& Keys, const UStaticMesh& Cut)
{
	const auto& Vertices = Cut.GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
	for (uint32 Index = 0; Index < Vertices.GetNumVertices(); ++Index)
	{
		Keys.Add(BindKey(Vertices.VertexPosition(Index)));
	}
}

TSet<FIntVector> ParkedGear(const AMurimResidentActor& Person)
{
	TSet<FIntVector> Cut;
	for (const auto Thing : {EMurimResidentThing::Left, EMurimResidentThing::Right, EMurimResidentThing::Load})
	{
		const auto* Piece = Person.GetThing(Thing);
		if (Piece && Piece->IsVisible() && !Piece->GetAttachParent())
		{
			AddCut(Cut, *Piece->GetStaticMesh());
		}
	}
	return Cut;
}

/** The separate FBX imports can round the same point to opposite sides of a grid line. */
bool IsParked(const TSet<FIntVector>& Cut, FIntVector Key)
{
	for (int32 X = -1; X <= 1; ++X)
	{
		for (int32 Y = -1; Y <= 1; ++Y)
		{
			for (int32 Z = -1; Z <= 1; ++Z)
			{
				if (Cut.Contains(Key + FIntVector(X, Y, Z)))
				{
					return true;
				}
			}
		}
	}
	return false;
}

FTransform TableOf(int32 Id)
{
	switch (Id)
	{
	case 19:
		return FTransform(FRotator(0, 45.76, 0), FVector(16561.03, -11540.47, 2484.78));
	case 170:
		return FTransform(FRotator(0, 70.56, 0), FVector(18600.41, -15348.49, 2996.98));
	case 174:
		return FTransform(FRotator(0, -134.24, 0), FVector(17651.65, -12549.32, 2748.18));
	default:
		return FTransform(FRotator(0, 70.56, 0), FVector(16489.84, -15613.25, 3073.38));
	}
}

/** Check pickup and return with the seated turn and the arms solved. Each table measures 82 by
 * 82.4 cm in plan. Include the space below the top to catch a knee against the apron. */
struct FTableWatch
{
	AMurimResidentActor& Person;
	TBitArray<> Hidden;
	FVector AtRest;
	double Clearance = MAX_dbl;
	double BowlCm = 0.0;
	double StickCm = 0.0;
	int32 Held = 0;
	bool bReturned = false;

	explicit FTableWatch(AMurimResidentActor& InPerson) : Person(InPerson)
	{
		const auto& Lod = Person.GetMesh()->GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
		const auto& Bind = Lod.StaticVertexBuffers.PositionVertexBuffer;
		const auto Cut = ParkedGear(Person);
		for (uint32 Index = 0; Index < Bind.GetNumVertices(); ++Index)
		{
			Hidden.Add(IsParked(Cut, BindKey(Bind.VertexPosition(Index))));
		}
		AtRest = Person.GetThing(EMurimResidentThing::Bowl)->GetComponentLocation();
	}

	void Sample()
	{
		if (bReturned)
		{
			return;
		}
		const auto* Bowl = Person.GetThing(EMurimResidentThing::Bowl);
		const auto* Sticks = Person.GetThing(EMurimResidentThing::Chopsticks);
		const bool bLifted = FVector::Dist(Bowl->GetComponentLocation(), AtRest) > 0.25;
		if (Held > 0 && !Bowl->GetAttachParent())
		{
			bReturned = true;
		}
		// Only the transfer near the table needs a full skin. The live-day test follows the rest.
		if (bLifted && FVector::Dist(Bowl->GetComponentLocation(), AtRest) > 38.0)
		{
			return;
		}
		auto& Mesh = *Person.GetMesh();
		const FTransform Local = Mesh.GetComponentTransform().GetRelativeTransform(TableOf(Person.GetPopulationId()));
		const TArray<FVector3f> Points = Skin(Mesh);
		const FVector Left = Mesh.GetSocketTransform(TEXT("hand_l"), RTS_Component).GetLocation();
		const FVector Right = Mesh.GetSocketTransform(TEXT("hand_r"), RTS_Component).GetLocation();
		const FVector Cup = Mesh.GetComponentTransform().InverseTransformPosition(Bowl->GetComponentLocation());
		const FVector Pinch = Mesh.GetComponentTransform().InverseTransformPosition(Sticks->GetComponentLocation());
		double NearCup = MAX_dbl, NearSticks = MAX_dbl;
		for (int32 Index = 0; Index < Points.Num(); ++Index)
		{
			const FVector V(Points[Index]);
			const double Margin = (Local.TransformPosition(V).GetAbs() - FVector(41, 41.2, 37.08)).GetMax();
			const bool bLeft = bLifted && FVector::DistSquared(V, Left) < 22.0 * 22.0;
			const bool bRight = bLifted && FVector::DistSquared(V, Right) < 22.0 * 22.0;
			if (Margin < Clearance || bLeft || bRight)
			{
				if (Hidden[Index])
				{
					continue;
				}
				Clearance = FMath::Min(Clearance, Margin);
				if (bLeft)
				{
					NearCup = FMath::Min(NearCup, FVector::Dist(V, Cup));
				}
				if (bRight)
				{
					NearSticks = FMath::Min(NearSticks, FVector::Dist(V, Pinch));
				}
			}
		}
		if (bLifted)
		{
			BowlCm = FMath::Max(BowlCm, NearCup);
			StickCm = FMath::Max(StickCm, NearSticks);
			++Held;
		}
	}

	void Check(FAutomationTestBase& Test) const
	{
		Test.AddInfo(FString::Printf(TEXT("Table %d clearance %.2f cm, %d samples, bowl %.2f cm, sticks %.2f cm"),
		                             Person.GetPopulationId(), Clearance, Held, BowlCm, StickCm));
		Test.TestTrue(TEXT("Reaches over the table"), Clearance > 0.0);
		Test.TestTrue(TEXT("Held the bowl and chopsticks before returning them"),
		              Held > 5 && bReturned && BowlCm < 8.0 && StickCm < 5.0);
	}
};

double LowestTwig(const UStaticMeshComponent& Broom)
{
	const auto& Vertices = Broom.GetStaticMesh()->GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
	double Lowest = MAX_dbl;
	for (uint32 Index = 0; Index < Vertices.GetNumVertices(); ++Index)
	{
		const FVector Local(Vertices.VertexPosition(Index));
		Lowest = FMath::Min(Lowest, Broom.GetComponentTransform().TransformPosition(Local).Z);
	}
	return Lowest;
}

double HandToShaft(const AMurimResidentActor& Person, const UStaticMeshComponent& Broom, bool bTop)
{
	const auto* Mesh = Person.GetMesh();
	const FVector First = Mesh->GetBoneLocation(bTop ? TEXT("middle_01_r") : TEXT("middle_01_l"));
	const FVector Last = Mesh->GetBoneLocation(bTop ? TEXT("middle_03_r") : TEXT("middle_03_l"));
	const FVector Hand = FMath::Lerp(First, Last, 0.5);
	const auto& At = Broom.GetComponentTransform();
	return FMath::PointDistToSegment(Hand, At.TransformPosition(FVector(0, 0, 12)),
	                                 At.TransformPosition(FVector(0, 0, -85)));
}

/** Across two mornings all five sweep. Compare every twig to the floor under the same broom at rest.
 * Allow for the arc from the wall into the first stroke, then require a full stroke on the floor. */
void CheckSweeping(FAutomationTestBase& Test, MurimResidentTravel::FCityWalk& City, UMurimTimeWeatherSubsystem& Time)
{
	struct FStroke
	{
		AMurimResidentActor* Person;
		const UStaticMeshComponent* Broom;
		double Floor;
		double WorstGap = 0.0;
		double Lowest = 0.0;
		double Top = 0.0;
		double Bottom = 0.0;
		int32 Samples = 0;
	};
	TArray<FStroke> Strokes;
	for (int32 Id : People)
	{
		auto* Person = City.Cast->FindResident(Id);
		const auto* Broom = Person->GetThing(EMurimResidentThing::Broom);
		if (!Test.TestTrue(TEXT("Broom at the wall over lunch"),
		                   Broom && Broom->IsVisible() && Broom->GetStaticMesh() && !Broom->GetAttachParent()))
		{
			return;
		}
		Strokes.Add({Person, Broom, LowestTwig(*Broom)});
	}
	for (int32 Day : {2, 3})
	{
		Time.ForceClockState(1, EMurimSeason::Spring, Day, Day == 2 ? 11700 : 11860);
		for (int32 Frame = 0; Frame < 240; ++Frame)
		{
			++GFrameCounter;
			City.World->Tick(LEVELTICK_All, 1.0f / 60.0f);
			for (FStroke& Stroke : Strokes)
			{
				const auto& Body = Stroke.Person->GetMoves();
				if (Body.GetMove() != EMove::Sweep || !Stroke.Broom->GetAttachParent())
				{
					continue;
				}
				const double Gap = LowestTwig(*Stroke.Broom) - Stroke.Floor;
				Stroke.Lowest = FMath::Min(Stroke.Lowest, Gap);
				if (Body.GetSeconds() > 0.32)
				{
					Stroke.Top = FMath::Max(Stroke.Top, HandToShaft(*Stroke.Person, *Stroke.Broom, true));
				}
				if (Body.GetSeconds() > 1.15)
				{
					Stroke.Bottom = FMath::Max(Stroke.Bottom, HandToShaft(*Stroke.Person, *Stroke.Broom, false));
					Stroke.WorstGap = FMath::Max(Stroke.WorstGap, FMath::Abs(Gap));
					++Stroke.Samples;
				}
			}
		}
	}
	for (const FStroke& Stroke : Strokes)
	{
		Test.AddInfo(FString::Printf(TEXT("Broom %d over %d frames, lowest %.2f cm, worst gap %.2f cm"),
		                             Stroke.Person->GetPopulationId(), Stroke.Samples, Stroke.Lowest, Stroke.WorstGap));
		Test.AddInfo(
		    FString::Printf(TEXT("Fingers to shaft, upper %.2f cm, lower %.2f cm"), Stroke.Top, Stroke.Bottom));
		Test.TestTrue(TEXT("Sweeps the floor"), Stroke.Samples >= 120 && Stroke.Lowest > -1.0 && Stroke.WorstGap < 1.0);
		Test.TestTrue(TEXT("Both hands on broom"), Stroke.Top < 2.0 && Stroke.Bottom < 2.0);
	}
}

/** The carried crate and its ropes were cut from the clothed character. Pair vertices by bind pose
 * to check the last loose frame against the first skinned frame, including the front of the harness. */
void CheckShouldering(FAutomationTestBase& Test, USkeletalMeshComponent& Mesh, const UStaticMesh& Load,
                      const FTransform& LastLoose)
{
	TSet<FIntVector> Loose;
	AddCut(Loose, Load);
	const int32 Count = Loose.Num();
	const auto& Lod = Mesh.GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
	const auto& Bind = Lod.StaticVertexBuffers.PositionVertexBuffer;
	const auto Worn = Skin(Mesh);
	double Farthest = 0;
	for (int32 Index = 0; Index < Worn.Num(); ++Index)
	{
		const FVector3f Point = Bind.VertexPosition(Index);
		if (Loose.Remove(BindKey(Point)))
		{
			const FVector Before = LastLoose.TransformPosition(FVector(Point));
			const FVector After = Mesh.GetComponentTransform().TransformPosition(FVector(Worn[Index]));
			Farthest = FMath::Max(Farthest, FVector::Dist(Before, After));
		}
	}
	Test.AddInfo(FString::Printf(TEXT("Shouldering crate, %d of %d points matched, worst step %.2f cm"),
	                             Count - Loose.Num(), Count, Farthest));
	Test.TestTrue(TEXT("Crate and ropes meet the worn load"),
	              Count > 3000 && Loose.Num() < Count / 100 && Farthest < 4);
}

bool VisiblePair(const AMurimDoorActor& Door)
{
	for (const auto* Leaf : {Door.GetPrimaryLeafMesh(), Door.GetSecondaryLeafMesh()})
	{
		if (!Leaf || !Leaf->GetStaticMesh() || !Leaf->IsRegistered() || !Leaf->IsVisible() || Leaf->bHiddenInGame)
		{
			return false;
		}
	}
	const double First = Door.GetPrimaryLeafPivot()->GetRelativeRotation().Yaw;
	const double Second = Door.GetSecondaryLeafPivot()->GetRelativeRotation().Yaw;
	return !Door.IsHidden() && FMath::Abs(FMath::FindDeltaAngleDegrees(180.0 - First, Second)) < 0.01 &&
	       FMath::Abs(FMath::Abs(First) - Door.GetDoorModel().GetCurrentYawOffsetDeg()) < 0.01;
}

/** A mesh can stay visible and still jump when the hands take over from the ground. Compare the drawn
 * vertices across that frame, including rotation about a joint far from the centre of the basket. */
struct FLoadWatch
{
	explicit FLoadWatch(EMurimResidentThing InThing) : Thing(InThing) {}

	EMurimResidentThing Thing;
	FTransform Previous;
	FVector Centre = FVector::ZeroVector;
	bool bSeen = false;
	bool bOnFloor = false;
	int32 Lifts = 0;
	double PickupCm = 0;
	double FloorErrorCm = 0;
	double StepCm = 0;
	bool bCrate = false;
	double FingerGapCm = 0;
	int32 Grips = 0;

	void Sample(const AMurimResidentActor& Person)
	{
		const auto* Piece = Person.GetThing(Thing);
		if (!Piece || !Piece->IsVisible())
		{
			bSeen = false;
			return;
		}
		const FTransform Now = Piece->GetComponentTransform();
		const bool bDown = !Piece->GetAttachParent();
		const UStaticMesh* Shape = Piece->GetStaticMesh();
		const FVector Here = Now.TransformPosition(Shape->GetBounds().Origin);
		bCrate = Person.GetPopulationId() == 173 && Thing == EMurimResidentThing::Load;
		if (bCrate && !bDown)
		{
			// Sample the loaded swing, after the reach and before the shoulders take the weight.
			const auto& Body = Person.GetMoves();
			const double Fraction = Body.GetSeconds() / Person.GetAnim()->GetLengthSec(Body.GetClip());
			const double Rise = Body.GetMove() == EMove::PutOn ? Fraction : 1.0 - Fraction;
			if (Rise > 0.3 && Rise < 0.49)
			{
				const auto* Mesh = Person.GetMesh();
				const FVector Finger = FMath::Lerp(Mesh->GetSocketLocation(TEXT("middle_01_l")),
				                                   Mesh->GetSocketLocation(TEXT("middle_03_l")), 0.8);
				const FVector Loop = Now.TransformPosition(FVector(-10.45, 17.14, 133.73));
				FingerGapCm = FMath::Max(FingerGapCm, FVector::Dist(Finger, Loop));
				++Grips;
			}
		}
		if (bSeen)
		{
			StepCm = FMath::Max(StepCm, FVector::Dist(Centre, Here));
		}
		if (bSeen && bOnFloor && !bDown)
		{
			++Lifts;
			double Low = DBL_MAX;
			const auto& Points = Shape->GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
			for (uint32 Index = 0; Index < Points.GetNumVertices(); ++Index)
			{
				const FVector Local(Points.VertexPosition(Index));
				const FVector Before = Previous.TransformPosition(Local);
				Low = FMath::Min(Low, Before.Z);
				PickupCm = FMath::Max(PickupCm, FVector::Dist(Before, Now.TransformPosition(Local)));
			}
			FloorErrorCm = FMath::Max(FloorErrorCm, FMath::Abs(Low - Person.GetThingsPlaceCm().Z));
		}
		Previous = Now;
		Centre = Here;
		bSeen = true;
		bOnFloor = bDown;
	}

	void Check(FAutomationTestBase& Test, const FString& Who, int32 Drops) const
	{
		const FString Item = Who + TEXT(" ") + MurimResidentMoves::NameOf(Thing);
		if (bCrate)
		{
			Test.AddInfo(FString::Printf(TEXT("Crate rope, %d samples, largest grip gap %.2f cm"), Grips, FingerGapCm));
			Test.TestTrue(Who + TEXT(" guides the crate by its rope"),
			              Grips >= Lifts && FingerGapCm < 3.0 && StepCm < 10.0);
		}
		Test.AddInfo(
		    FString::Printf(TEXT("%s %d lifts, max %.2f cm at pickup, %.2f cm off floor, %.2f cm single frame"), *Item,
		                    Lifts, PickupCm, FloorErrorCm, StepCm));
		// The final breakfast can leave the gear beside the stool.
		Test.TestTrue(Item + TEXT(" comes off the floor without a jump"),
		              Lifts >= Drops - 1 && Lifts <= Drops && PickupCm < 2.0 && FloorErrorCm < 3.0 && StepCm < 20.0);
	}
};

/** The same tool must stay on the table or at the wall between uses. Changing the attachment must
 * not move it. Compare the ends as well as the grip, since a broom is longer than a metre. */
struct FSharedWatch
{
	EMurimResidentThing Thing;
	FTransform Parked;
	FTransform Previous;
	FBox Box{ForceInit};
	bool bStarted = false;
	bool bHeld = false;
	bool bMoved = false;
	double TransferCm = 0.0;
	double StepCm = 0.0;
	int32 Pickups = 0;

	explicit FSharedWatch(EMurimResidentThing InThing) : Thing(InThing) {}

	bool Sample(const AMurimResidentActor& Person)
	{
		const auto* Piece = Person.GetThing(Thing);
		if (!Piece || !Piece->IsVisible())
		{
			return false;
		}
		const auto& Now = Piece->GetComponentTransform();
		const bool bAttached = Piece->GetAttachParent() != nullptr;
		if (!bStarted)
		{
			Parked = Previous = Now;
			// The render bounds are deliberately padded. Measure the actual bowl, sticks and broom.
			const auto& Vertices =
			    Piece->GetStaticMesh()->GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
			for (uint32 Index = 0; Index < Vertices.GetNumVertices(); ++Index)
			{
				Box += FVector(Vertices.VertexPosition(Index));
			}
			bStarted = true;
		}
		if (!bAttached && !Now.Equals(Parked, 0.01))
		{
			return false;
		}
		if (bHeld || bAttached)
		{
			const double Travel =
			    FMath::Max(FVector::Dist(Previous.TransformPosition(Box.Min), Now.TransformPosition(Box.Min)),
			               FVector::Dist(Previous.TransformPosition(Box.Max), Now.TransformPosition(Box.Max)));
			if (bAttached != bHeld)
			{
				TransferCm = FMath::Max(TransferCm, Travel);
				Pickups += bAttached;
			}
			StepCm = FMath::Max(StepCm, Travel);
			bMoved |= FVector::Dist(Now.GetLocation(), Parked.GetLocation()) > 5.0;
		}
		bHeld = bAttached;
		Previous = Now;
		return true;
	}

	void Check(FAutomationTestBase& Test, const FString& Who) const
	{
		const FString Item = Who + TEXT(" ") + MurimResidentMoves::NameOf(Thing);
		Test.AddInfo(FString::Printf(TEXT("%s %d uses, handoff %.2f cm, largest step %.2f cm"), *Item, Pickups,
		                             TransferCm, StepCm));
		Test.TestTrue(Item + TEXT(" continuous across handoff"), TransferCm < 0.5 && StepCm < 28.0);
		Test.TestTrue(Item + TEXT(" in use"),
		              Thing == EMurimResidentThing::Broom ? Pickups == 0 || bMoved : Pickups == 4 && bMoved);
	}
};

struct FTrace
{
	TArray<FSharedWatch, TInlineAllocator<3>> Shared;
	TArray<FLoadWatch, TInlineAllocator<2>> Gear;
	AMurimResidentActor* Person = nullptr;
	FVector Was = FVector::ZeroVector;
	FVector PutDown = FVector::ZeroVector;
	FTransform Load;
	FMurimLaneOrder Job;
	double Metres = 0;
	double LoadedMetres = 0;
	double Still = 0;
	double LongestWait = 0;
	int32 Doors = 0;
	int32 Meals = 0;
	int32 Work = 0;
	int32 Sleeps = 0;
	int32 Drops = 0;
	bool bAtDoor = false;
	bool bDown = false;
	bool bDone = false;
	bool bBlocked = false;
};

bool Performed(const FMurimLaneOrder& Job, EMove Move, bool bDown)
{
	switch (Job.Task)
	{
	case ETask::Work:
		return Move == EMove::Work;
	case ETask::Sweep:
		return Move == EMove::Sweep;
	case ETask::Sleep:
		return Move == EMove::Sleep;
	case ETask::Eat:
		return Move == EMove::Eat;
	case ETask::Unload:
		return bDown;
	default:
		return Move == EMove::Idle;
	}
}

constexpr float Seconds = 0.05f;

// HasOwnLoad() answers whether the load is on their back *now*. Check the same people with it off.
bool IsCarrier(int32 Id)
{
	return Id == 17 || Id == 173;
}

/** The pack is part of the body except while held separately or standing on the ground. */
bool HasOneLoad(const AMurimResidentActor& Person)
{
	const auto* Load = Person.GetThing(EMurimResidentThing::Load);
	const auto& Slots = Person.GetMesh()->GetCustomPrimitiveData().Data;
	const int32 Aside = MurimResidentMaterial::AsideSlot;
	if (!Load || !Slots.IsValidIndex(Aside))
	{
		return false;
	}
	return Load->IsVisible() ? Slots[Aside] == static_cast<float>(Person.GetResident().Id) : Slots[Aside] == 0.0f;
}

bool CheckThings(FAutomationTestBase& Test, FTrace& Trace)
{
	auto* Person = Trace.Person;
	const auto& Body = Person->GetMoves();
	const int32 Id = Person->GetPopulationId();
	if (IsCarrier(Id) && !HasOneLoad(*Person))
	{
		Test.AddError(FString::Printf(TEXT("Missing or duplicate load for %d in %s"), Id,
		                              MurimResidentMoves::NameOf(Body.GetMove())));
		return false;
	}
	if (Body.HasThingsOff())
	{
		if (IsCarrier(Id) && Body.GetMove() != EMove::PutOn)
		{
			const auto* Load = Person->GetThing(EMurimResidentThing::Load);
			if (!Load || !Load->IsVisible() || Load->GetAttachParent() ||
			    (Trace.bDown && !Load->GetComponentTransform().Equals(Trace.Load, 0.01)))
			{
				Test.AddError(FString::Printf(TEXT("Load of %d moved or disappeared in %s"), Id,
				                              MurimResidentMoves::NameOf(Body.GetMove())));
				return false;
			}
			Trace.Load = Load->GetComponentTransform();
		}
		if (!Trace.bDown)
		{
			Trace.PutDown = Person->GetThingsPlaceCm();
			++Trace.Drops;
		}
		else if (!Person->GetThingsPlaceCm().Equals(Trace.PutDown, 0.01))
		{
			Test.AddError(TEXT("Grounded gear followed the resident"));
			return false;
		}
	}
	Trace.bDown = Body.HasThingsOff();
	return true;
}

bool CheckSpace(FAutomationTestBase& Test, const UMurimResidentLaneSubsystem& Lane, const FTrace* Traces, int32 Index)
{
	const auto* Person = Traces[Index].Person;
	const int32 Id = People[Index];
	const FVector Here = Person->GetActorLocation();
	for (int32 Other = 0; Other < Index; ++Other)
	{
		const auto* Neighbour = Traces[Other].Person;
		const double Radius =
		    Person->GetBody()->GetScaledCapsuleRadius() + Neighbour->GetBody()->GetScaledCapsuleRadius();
		const FVector Gap = Neighbour->GetActorLocation() - Here;
		if (Id == 173 && People[Other] == 17 && Lane.IsAtAppointment(Id) && Lane.IsAtAppointment(17) &&
		    Lane.CurrentOrder(Id)->Place == EPlace::Post && Lane.CurrentOrder(17)->Place == EPlace::Post &&
		    Gap.Size2D() < 150.0)
		{
			Test.AddError(TEXT("The grower and carrier crowd one another at work"));
			return false;
		}
		if (FMath::Abs(Gap.Z) < 100.0 && Gap.Size2D() + 0.5 < Radius)
		{
			Test.AddError(
			    FString::Printf(TEXT("%d overlaps %d at %s"), Id, Neighbour->GetPopulationId(), *Here.ToString()));
			return false;
		}
	}
	return true;
}

void CheckAppointment(FAutomationTestBase& Test, FTrace& Trace, const FMurimLaneOrder& Job, bool bThere,
                      TFunctionRef<FString()> Where)
{
	const auto& Body = Trace.Person->GetMoves();
	const EMove Move = Body.GetMove();
	if (Job.Seed != Trace.Job.Seed)
	{
		if (!Trace.bDone)
		{
			Test.AddError(FString::Printf(TEXT("Missed part=%d place=%d task=%d since %d, %s"), int32(Trace.Job.Part),
			                              int32(Trace.Job.Place), int32(Trace.Job.Task), Trace.Job.StartTick,
			                              *Where()));
		}
		Trace.Job = Job;
		Trace.bDone = false;
	}
	if (!Trace.bDone && bThere && Performed(Job, Move, Body.HasThingsOff()))
	{
		Trace.bDone = true;
		Trace.Meals += Move == EMove::Eat;
		Trace.Work += Move == EMove::Work;
		Trace.Sleeps += Move == EMove::Sleep;
		UE_LOG(LogTemp, Verbose, TEXT("[Follow] place=%d task=%d %s"), int32(Job.Place), int32(Job.Task), *Where());
	}
}

bool CheckStep(FAutomationTestBase& Test, MurimResidentTravel::FCityWalk& City, UMurimResidentLaneSubsystem& Lane,
               UMurimResidentMoveSubsystem& Moves, const FMurimClockModel& Clock, FTrace* Traces, int32 Index,
               float FrameSec)
{
	FTrace& Trace = Traces[Index];
	const int32 Id = People[Index];
	auto* Person = Trace.Person;
	if (!IsValid(Person) || Person != City.Cast->FindResident(Id) || Person->GetLookId() != Id || Person->IsHidden() ||
	    !Person->GetMesh()->IsVisible() || !Lane.CurrentOrder(Id))
	{
		Test.AddError(TEXT("Lost or replaced a resident"));
		return false;
	}
	const auto& Job = *Lane.CurrentOrder(Id);
	const auto& Body = Person->GetMoves();
	const EMove Move = Body.GetMove();
	const FVector Here = Person->GetActorLocation();
	const double Cm = FVector::Dist2D(Trace.Was, Here);
	const auto Travel = City.Travel->GetState(Person);
	const bool bWalking = Travel == EMurimWalkState::Walking || Travel == EMurimWalkState::Waiting;
	const auto Where = [&]()
	{
		return FString::Printf(TEXT("id=%d tick=%d at %s, %s, walk=%d"), Id, Clock.GetTickInDay(), *Here.ToString(),
		                       MurimResidentMoves::NameOf(Move), int32(Travel));
	};
	if (Id > 24)
	{
		const auto* Original = City.Cast->FindResident(Person->GetResident().Id);
		if (!Original || FVector::Dist2D(Here, Original->GetActorLocation()) < 2000.0)
		{
			Test.AddError(FString::Printf(TEXT("Repeated face within 20 m, %s"), *Where()));
			return false;
		}
	}
	if (Here.ContainsNaN() || Cm > 140.0 * FrameSec + 0.01 ||
	    FMath::Abs(Here.Z - Trace.Was.Z) > 2 * FMurimFooting::StepCm + 0.5)
	{
		Test.AddError(FString::Printf(TEXT("Skipped %.1f cm from %s, %s"), Cm, *Trace.Was.ToString(), *Where()));
		return false;
	}
	const int32 MostCycles = Move == EMove::Work ? 3 : Move == EMove::Eat ? 6 : Move == EMove::Sweep ? 7 : 0;
	if (MostCycles && Body.GetSeconds() > MostCycles * Person->GetAnim()->GetLengthSec(Body.GetClip()) + Seconds * 2)
	{
		Test.AddError(FString::Printf(TEXT("Activity repeated without a break, %s"), *Where()));
		return false;
	}
	CheckAppointment(Test, Trace, Job, Lane.IsAtAppointment(Id), Where);
	if (Travel == EMurimWalkState::Blocked && !Trace.bBlocked)
	{
		Test.AddError(FString::Printf(TEXT("Blocked %s"), *Where()));
	}
	Trace.bBlocked = Travel == EMurimWalkState::Blocked;
	Trace.Still = bWalking && Cm < 0.001 ? Trace.Still + FrameSec : 0;
	Trace.LongestWait = FMath::Max(Trace.LongestWait, Trace.Still);
	Trace.Metres += Cm * 0.01;
	Trace.LoadedMetres += Move == EMove::Loaded ? Cm * 0.01 : 0;
	const bool bAtDoor = Moves.IsAtDoor(*Person);
	Trace.Doors += bAtDoor && !Trace.bAtDoor;
	Trace.bAtDoor = bAtDoor;
	Trace.Was = Here;
	return CheckThings(Test, Trace) && CheckSpace(Test, Lane, Traces, Index);
}

bool Follow(FAutomationTestBase& Test, MurimResidentTravel::FCityWalk& City, uint64 Seed, int32 Day, bool bLive = false)
{
	auto* Lane = City.World->GetSubsystem<UMurimResidentLaneSubsystem>();
	auto* Moves = City.World->GetSubsystem<UMurimResidentMoveSubsystem>();
	auto* Time = City.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	if (!Test.TestTrue(TEXT("Lane and movement"), Lane && Moves && Time))
	{
		return false;
	}
	FMurimClockConfig Config;
	Config.InitialTickInDay = 4 * 1800 + 1500;
	FMurimClockModel Clock(Config);
	Clock.AdvanceByTicks(Day * 43200);
	const auto Frame = [&](float FrameSec)
	{
		if (bLive)
		{
			++GFrameCounter;
			City.World->Tick(LEVELTICK_All, FrameSec);
			Clock = Time->GetClockModel();
		}
		else
		{
			Lane->StepForTest(Clock, Seed, Seconds);
			Moves->Step(Seconds);
			City.Step(Seconds);
			Clock.AdvanceByTicks(1);
		}
	};
	Time->ForceClockState(1, Clock.GetSeason(), Clock.GetDayOfSeason(), Clock.GetTickInDay());
	Time->ForceWeather(Day >= 18 ? EMurimWeatherState::Snow : EMurimWeatherState::Clear, true);
	if (bLive)
	{
		Time->SetForcedSeed(Seed);
		Lane->EnableForTest();
	}
	Frame(Seconds);
	FTrace Traces[UE_ARRAY_COUNT(People)];
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(People); ++Index)
	{
		FTrace& Trace = Traces[Index];
		const int32 Id = People[Index];
		Trace.Person = City.Cast->FindResident(Id);
		if (!Test.TestTrue(*FString::Printf(TEXT("Present at dawn %d"), Id), Trace.Person && Lane->CurrentOrder(Id)))
		{
			return false;
		}
		Trace.Was = Trace.Person->GetActorLocation();
		const auto* Mesh = Trace.Person->GetMesh();
		Test.TestTrue(TEXT("Pose and load stay current out of sight"),
		              !Mesh->bEnableUpdateRateOptimizations &&
		                  Mesh->VisibilityBasedAnimTickOption ==
		                      EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones);
		if (bLive)
		{
			for (const auto Thing : {EMurimResidentThing::Left, EMurimResidentThing::Right, EMurimResidentThing::Load})
			{
				if (Trace.Person->GetThing(Thing))
				{
					Trace.Gear.Emplace(Thing);
				}
			}
			Test.TestFalse(TEXT("Has personal gear to follow"), Trace.Gear.IsEmpty());
			Trace.Shared.Emplace(EMurimResidentThing::Bowl);
			Trace.Shared.Emplace(EMurimResidentThing::Chopsticks);
			Trace.Shared.Emplace(EMurimResidentThing::Broom);
		}
		Trace.Job = *Lane->CurrentOrder(Id);
		Test.TestTrue(*FString::Printf(TEXT("Already asleep %d at %s"), Id, *Trace.Was.ToString()),
		              Trace.Person->GetMoves().GetMove() == EMove::Sleep);
	}

	// From before the earliest dawn to after the last breakfast begins on the following day.
	const uint64 StartTick = Clock.GetTotalTicks();
	for (int32 Tick = 0; Tick < 43200 + 2400; ++Tick)
	{
		// Vary the full world's frame rate every 15 seconds. Watch every frame, including those
		// between clock ticks. The calendar sweep advances the simulation one fixed tick at a time.
		const int32 Frames = bLive ? 1 + (Tick / 300) % 6 : 1;
		const float FrameSec = Seconds / Frames;
		for (int32 Sub = 0; Sub < Frames; ++Sub)
		{
			Frame(FrameSec);
			for (int32 Index = 0; Index < UE_ARRAY_COUNT(People); ++Index)
			{
				if (!CheckStep(Test, City, *Lane, *Moves, Clock, Traces, Index, FrameSec))
				{
					return false;
				}
				for (auto& Item : Traces[Index].Gear)
				{
					Item.Sample(*Traces[Index].Person);
				}
				for (auto& Item : Traces[Index].Shared)
				{
					if (!Item.Sample(*Traces[Index].Person))
					{
						Test.AddError(FString::Printf(TEXT("Resident %d lost or moved a parked %s"), People[Index],
						                              MurimResidentMoves::NameOf(Item.Thing)));
						return false;
					}
				}
			}
		}
	}
	Test.TestEqual(TEXT("Full day and both dawns"), Clock.GetTotalTicks() - StartTick, uint64(45600));
	for (const FTrace& Trace : Traces)
	{
		const FString Who = FString::Printf(TEXT("Resident %d"), Trace.Person->GetPopulationId());
		Test.AddInfo(FString::Printf(
		    TEXT("%s %.1f m (%.1f m loaded), %d doors, %d meals, %d jobs, %d drops, %.2f s longest stop on a walk"),
		    *Who, Trace.Metres, Trace.LoadedMetres, Trace.Doors, Trace.Meals, Trace.Work, Trace.Drops,
		    Trace.LongestWait));
		Test.TestTrue(Who + TEXT(" through doors"), Trace.Doors > 0);
		Test.TestTrue(Who + TEXT(" works, puts down gear, eats and sleeps through to tomorrow"),
		              Trace.Work >= 3 && Trace.Drops >= 4 && Trace.Meals == 4 && Trace.Sleeps >= 2);
		Test.TestTrue(Who + TEXT(" keeps moving"), Trace.LongestWait < 8.0 && Trace.Metres > 10.0);
		if (IsCarrier(Trace.Person->GetPopulationId()))
		{
			Test.TestTrue(Who + TEXT(" carries own load"), Trace.LoadedMetres > 10);
		}
		for (const auto& Item : Trace.Gear)
		{
			Item.Check(Test, Who, Trace.Drops);
		}
		for (const auto& Item : Trace.Shared)
		{
			Item.Check(Test, Who);
		}
	}
	return !Test.HasAnyErrors();
}
} // namespace MurimLaneFollow

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneFollowTest, "MurimGame.Runtime.Residents.T_ENG_91_Follow",
                                 MurimResidentTravel::Flags)
bool FMurimLaneFollowTest::RunTest(const FString&)
{
	MurimResidentTravel::FCityWalk City;
	if (!TestTrue(TEXT("Saved city with all doors"), City.Start()))
	{
		return false;
	}
	for (int32 Day = 0; Day < 24; ++Day)
	{
		AddInfo(FString::Printf(TEXT("Day %d"), Day + 1));
		MurimLaneFollow::Follow(*this, City, 20260101, Day);
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneWorldDayTest, "MurimGame.Runtime.Residents.T_ENG_93_LiveDay",
                                 MurimResidentTravel::Flags)
bool FMurimLaneWorldDayTest::RunTest(const FString&)
{
	MurimResidentTravel::FCityWalk City;
	return TestTrue(TEXT("Streamed city"), City.Start()) && MurimLaneFollow::Follow(*this, City, 20260101, 20, true);
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneCrowdedTest, "MurimGame.Runtime.Residents.T_ENG_96_SameDeparture",
                                 MurimResidentTravel::Flags)
bool FMurimLaneCrowdedTest::RunTest(const FString&)
{
	MurimResidentTravel::FCityWalk City;
	if (!TestTrue(TEXT("Saved city"), City.Start()))
	{
		return false;
	}
	// Last winter day, with each of the first six departure times tied in turn for the orchard household,
	// then for the two people on opposite ends of the lower steps. Finally short shifts and visits.
	TArray<FMurimResidentRoutine> People;
	FMurimClockConfig Config;
	if (!TestTrue(TEXT("Shipped routines"), FMurimRoutineData::Load(People, Config)))
	{
		return false;
	}
	constexpr int32 Seeds[] = {125,   361,   173,   2907,  1653,  1501,  834,   2808,  1065,  2623,  1296,  1502,
	                           1451,  5737,  2981,  3441,  2987,  13989, 18018, 6444,  181,   3746,  19609, 1120,
	                           1183,  1305,  1381,  1583,  2550,  3533,  3899,  5272,  5581,  5967,  6762,  6812,
	                           9069,  9493,  9841,  11910, 12533, 13291, 13777, 13913, 14607, 14930, 15455, 15641,
	                           15929, 16906, 17256, 17309, 17357, 17442, 19783, 19868, 20387, 21224, 21352, 21455,
	                           22244, 22334, 22552, 23344, 23358, 23693, 24739, 25804};
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Seeds); ++Index)
	{
		const int32 Seed = Seeds[Index];
		AddInfo(FString::Printf(TEXT("Winter departure seed %d"), Seed));
		if (Index < 12)
		{
			const auto Leave = [&](int32 Id)
			{
				const auto* Row =
				    People.FindByPredicate([Id](const FMurimResidentRoutine& R) { return R.ResidentId == Id; });
				return Row ? MurimResidentRoutineModel::PlanDay(Seed, *Row, 23, Config).Stops[Index % 6].LeaveTick
				           : -Id;
			};
			TestEqual(TEXT("Depart on the very same tick"), Leave(Index < 6 ? 17 : 19), Leave(Index < 6 ? 173 : 174));
		}
		MurimLaneFollow::Follow(*this, City, Seed, 23);
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneBlockedTest, "MurimGame.Runtime.Residents.T_ENG_95_TemporarilyOccupied",
                                 MurimResidentTravel::Flags)
bool FMurimLaneBlockedTest::RunTest(const FString&)
{
	MurimResidentTravel::FCityWalk City;
	if (!TestTrue(TEXT("Streamed city"), City.Start()))
	{
		return false;
	}
	auto* Lane = City.World->GetSubsystem<UMurimResidentLaneSubsystem>();
	auto* Time = City.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	auto* Grower = City.Cast->FindResident(17);
	auto* Obstacle = City.Cast->FindResident(4);
	if (!TestTrue(TEXT("Lane and two bodies"), Lane && Time && Grower && Obstacle))
	{
		return false;
	}
	Lane->EnableForTest();
	Time->ForceClockState(1, EMurimSeason::Spring, 3, 23500); // At lunch. She sets off at 23644.
	const auto Frame = [&City]()
	{
		++GFrameCounter;
		City.World->Tick(LEVELTICK_All, 0.05f);
	};
	Frame();
	const auto& Spot = Grower->GetResident().FeetCm;
	const FVector Goal(Spot.X, Spot.Y, Spot.Z);
	const FVector Original = Obstacle->GetActorLocation();
	Obstacle->SetActorLocation(Goal);
	TestFalse(TEXT("Occupied post"), FMurimFooting(*City.World, Grower).CanStand(Goal));
	FVector Before = Grower->GetActorLocation();
	bool bRecovered = false;
	bool bLoaded = false;
	for (int32 Tick = 0; Tick < 20 * 120; ++Tick)
	{
		if (Tick == 20 * 30)
		{
			const auto* Job = Lane->CurrentOrder(17);
			TestTrue(TEXT("Waits for the post without displacing the occupant"),
			         Job && Job->Place == EMurimLanePlace::Post && !Lane->IsAtAppointment(17) &&
			             Obstacle->GetActorLocation().Equals(Goal, 0.1) && FVector::Dist2D(Before, Goal) > 100);
			Obstacle->SetActorLocation(Original);
		}
		Frame();
		const FVector Here = Grower->GetActorLocation();
		const double Cm = FVector::Dist2D(Here, Before);
		if (Cm > 7.01)
		{
			AddError(TEXT("Skipped a step while waiting or recovering"));
			return false;
		}
		Before = Here;
		bLoaded |= Cm > 1 && Grower->GetMoves().GetMove() == EMurimResidentMove::Loaded;
		if (Lane->IsAtAppointment(17) && Grower->GetMoves().GetMove() == EMurimResidentMove::Work &&
		    FVector::Dist2D(Here, Goal) < 4)
		{
			bRecovered = true;
			break;
		}
	}
	return TestTrue(TEXT("Walked back to work with her basket once the space cleared"), bRecovered && bLoaded);
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneGateTest, "MurimGame.Runtime.Residents.T_ENG_94_OrchardDoor",
                                 MurimResidentTravel::Flags)
bool FMurimLaneGateTest::RunTest(const FString&)
{
	MurimResidentTravel::FCityWalk City;
	if (!TestTrue(TEXT("Furnished city"), City.Start()))
	{
		return false;
	}
	auto* Lane = City.World->GetSubsystem<UMurimResidentLaneSubsystem>();
	auto* Time = City.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	auto* Gate = City.Doors->FindDoorById(TEXT("D5-21_Door_01"));
	if (!TestTrue(TEXT("Orchard double door"), Lane && Time && Gate && Gate->GetSecondaryLeafPivot()))
	{
		return false;
	}
	Lane->EnableForTest();
	const auto CheckGate = [&](int32 Hz)
	{
		AddInfo(FString::Printf(TEXT("Orchard departure at %d Hz"), Hz));
		Time->ForceClockState(1, EMurimSeason::Spring, 3, 13020);
		const auto Frame = [&City, Hz]()
		{
			++GFrameCounter;
			City.World->Tick(LEVELTICK_All, 1.f / Hz);
		};
		Frame();
		auto* Porter = City.Cast->FindResident(173);
		if (!TestNotNull(TEXT("Carrier"), Porter))
		{
			return;
		}
		auto& Mesh = *Porter->GetMesh();
		Mesh.SetForcedLOD(1);
		const auto* Pack = Porter->GetThing(EMurimResidentThing::Load);
		if (!TestNotNull(TEXT("Carrier's pack"), Pack))
		{
			return;
		}
		bool bShouldered = false;
		double Clearance = MAX_dbl;
		double Palm = MAX_dbl;
		double PeakSpeed = 0;
		double PeakSwing = 0;
		MurimResidentFeet::FFeetWatch FeetWatch(*Porter);
		int32 Peak = 0;
		bool bOpened = false;
		const auto& Door = Gate->GetDoorModel();
		for (int32 Index = 0; Index < Hz * 30; ++Index)
		{
			const bool bClosed = Door.IsFullyClosed();
			const FVector Back = Mesh.GetBoneLocation(TEXT("spine_01"));
			const double Angle = Gate->GetSecondaryLeafPivot()->GetRelativeRotation().Yaw;
			const bool bLoose = Pack->IsVisible();
			const FTransform Before = Pack->GetComponentTransform();
			Frame();
			if (bLoose && !Pack->IsVisible())
			{
				MurimLaneFollow::CheckShouldering(*this, Mesh, *Pack->GetStaticMesh(), Before);
				bShouldered = true;
			}
			if (!MurimLaneFollow::VisiblePair(*Gate))
			{
				AddError(TEXT("An orchard leaf disappeared or lost the motion of its pair"));
				return;
			}
			const double NextAngle = Gate->GetSecondaryLeafPivot()->GetRelativeRotation().Yaw;
			PeakSwing = FMath::Max(PeakSwing, FMath::Abs(FMath::FindDeltaAngleDegrees(Angle, NextAngle)) * Hz);
			if (Door.IsFullyClosed())
			{
				if (bOpened)
				{
					break;
				}
				continue;
			}
			bOpened |= Door.IsFullyOpen();
			FeetWatch.Sample(1.0 / Hz);
			PeakSpeed = FMath::Max(PeakSpeed, FVector::Dist2D(Back, Mesh.GetBoneLocation(TEXT("spine_01"))) * Hz);
			if (bClosed)
			{
				AddInfo(FString::Printf(TEXT("Orchard door starts at tick %d at %d Hz"),
				                        Time->GetClockModel().GetTickInDay(), Hz));
				const bool bLeft = Porter->GetAnim()->GetReach().bLeft;
				const FVector Hand = Mesh.GetBoneLocation(bLeft ? TEXT("middle_01_l") : TEXT("middle_01_r"));
				const FVector Feet = Porter->GetActorLocation();
				double Turned = 0;
				Palm = FVector::Dist(Hand, Gate->PalmOnLeaf(Feet, bLeft, Hand.Z - Feet.Z, 0, Turned));
			}
			Clearance = FMath::Min(Clearance, MurimResidentFeet::LeafToBody(*Gate, *Porter));
			if (Door.IsMoving())
			{
				TArray<FVector> WorldPoints;
				WorldPoints.Reserve(
				    Mesh.GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0].GetNumVertices());
				for (const FVector3f& Point : MurimLaneFollow::Skin(Mesh))
				{
					WorldPoints.Add(Mesh.GetComponentTransform().TransformPosition(FVector(Point)));
				}
				Peak = FMath::Max(Peak, MurimResidentFeet::InLeaf(*Gate, WorldPoints));
			}
		}
		AddInfo(
		    FString::Printf(TEXT("Orchard hand %.2f cm, torso clearance %.2f cm, most vertices in a moving leaf %d"),
		                    Palm, Clearance, Peak));
		TestTrue(TEXT("Shouldered the pack"), bShouldered);
		TestTrue(TEXT("Fully opened and closed"), bOpened && Door.IsFullyClosed());
		AddInfo(
		    FString::Printf(TEXT("Orchard motion spine %.1f cm/s, fastest ankle %.2f cm per 1/60 s, swing %.1f deg/s"),
		                    PeakSpeed, FeetWatch.PopCm, PeakSwing));
		TestTrue(TEXT("The leaves follow the 105 degree swing over 0.55 s"), PeakSwing <= 105.0 / 0.55 + 0.1);
		TestTrue(TEXT("The loaded retreat remains a step"), PeakSpeed < 300 && FeetWatch.PopCm < 12.0);
		TestTrue(TEXT("The hand preceded the opening"), Palm < 6.0);
		TestTrue(TEXT("The opening leaves cleared the carrier"), Clearance > 15.0 && Peak == 0);
	};
	for (int32 Hz : {60, 20, 30, 90, 120})
	{
		CheckGate(Hz);
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLaneSessionTest, "MurimGame.Runtime.Residents.T_ENG_92_LaneSession",
                                 MurimResidentTravel::Flags)
bool FMurimLaneSessionTest::RunTest(const FString&)
{
	using namespace MurimLaneFollow;
	MurimResidentTravel::FCityWalk City;
	if (!TestTrue(TEXT("Streamed game world"), City.Start()))
	{
		return false;
	}
	auto* Lane = City.World->GetSubsystem<UMurimResidentLaneSubsystem>();
	auto* Time = City.World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	auto* Gate = City.Doors->FindDoorById(TEXT("D5-21_Door_01"));
	if (!TestTrue(TEXT("Live lane, clock and gate"), Lane && Time && Gate))
	{
		return false;
	}
	auto Frames = [&City](int32 Count)
	{
		for (int32 I = 0; I < Count; ++I)
		{
			++GFrameCounter;
			City.World->Tick(LEVELTICK_All, 0.05f);
		}
	};
	Lane->EnableForTest();
	Time->ForceClockState(1, EMurimSeason::Spring, 3, 6 * 1800 + 1199);
	Frames(2);
	TestEqual(TEXT("Only three copies"), City.Cast->CountResidents(), 27);
	TArray<AMurimResidentActor*> Same;
	for (int32 Id : People)
	{
		auto* Person = City.Cast->FindResident(Id);
		if (!TestTrue(TEXT("Person has a live day"), Person && Lane->CurrentOrder(Id)))
		{
			return false;
		}
		Same.Add(Person);
		Person->GetMesh()->SetForcedLOD(1);
	}
	AMurimResidentActor& Porter = *City.Cast->FindResident(173);
	const FVector Start = Porter.GetActorLocation();
	const FVector OtherLane = City.Person->GetActorLocation();
	bool bPaused = false;
	bool bWalked = false;
	for (int32 I = 0; I < 3000; ++I)
	{
		const FVector Before = Porter.GetActorLocation();
		Frames(1);
		const double Cm = FVector::Dist2D(Before, Porter.GetActorLocation());
		if (Cm > 7.01 || City.Travel->GetState(&Porter) == EMurimWalkState::Blocked)
		{
			AddError(TEXT("Porter skipped a step or stalled"));
			return false;
		}
		bWalked |= Cm > 0.5 && Porter.GetMoves().GetMove() == EMove::Loaded && !Porter.GetAnim()->IsStanding();
		if (!bPaused && Gate->GetDoorModel().IsMoving())
		{
			const double Gap = Gate->GetDoorModel().GetOpenAmount01();
			const FVector Still = Porter.GetActorLocation();
			const uint64 Tick = Time->GetClockModel().GetTotalTicks();
			City.Mode->OpenPauseMenu();
			Frames(12);
			TestEqual(TEXT("Gate pauses"), Gate->GetDoorModel().GetOpenAmount01(), Gap);
			TestEqual(TEXT("Porter pauses"), Porter.GetActorLocation(), Still);
			TestEqual(TEXT("Clock pauses"), Time->GetClockModel().GetTotalTicks(), Tick);
			City.Mode->ClosePauseMenu();
			bPaused = true;
		}
		if (bWalked && bPaused && Gate->GetDoorModel().IsFullyOpen())
		{
			break;
		}
	}
	TestTrue(TEXT("A loaded walk out of the orchard house"),
	         bWalked && bPaused && FVector::Dist(Start, Porter.GetActorLocation()) > 100);
	// Skip under the actual modal while someone holds a door. Nobody must continue the old trip afterwards.
	City.Mode->OpenPassTimeModal();
	Frames(2);
	City.Mode->CommitPassTimeJump(EMurimPassTimePreset::CustomHours, 18);
	Frames(40);
	TestTrue(TEXT("Released the old doorway"), Gate->GetDoorModel().IsFullyClosed());
	for (AMurimResidentActor* Person : Same)
	{
		TestTrue(*FString::Printf(TEXT("%d already sleeping after the skip"), Person->GetPopulationId()),
		         Person->GetMoves().GetMove() == EMove::Sleep && Person->GetMoves().HasThingsOff() &&
		             City.Travel->GetState(Person) == EMurimWalkState::Idle);
		TestTrue(*FString::Printf(TEXT("%d has closed both eyes"), Person->GetPopulationId()),
		         Person->GetAnim()->GetFace().Blink > 0.99 &&
		             Person->GetMesh()->GetMorphTarget(TEXT("eyeBlinkLeft")) > 0.9f &&
		             Person->GetMesh()->GetMorphTarget(TEXT("eyeBlinkRight")) > 0.9f);
	}
	TestTrue(TEXT("Leave other lanes alone"), !Lane->CurrentOrder(1) && OtherLane == City.Person->GetActorLocation());
	const auto* Linen = Lane->LinenForTest();
	CheckBeds(*this, Linen, *City.Cast);
	Time->ForceClockState(1, EMurimSeason::Spring, 3, 12 * 1800);
	Frames(1);
	TArray<FTableWatch> Tables;
	for (AMurimResidentActor* Person : Same)
	{
		if (!TestTrue(TEXT("Dishes present"),
		              Person->GetThing(EMurimResidentThing::Bowl) && Person->GetThing(EMurimResidentThing::Chopsticks)))
		{
			return false;
		}
		Tables.Emplace(*Person);
	}
	const auto AtLunch = [&]()
	{
		Frames(1);
		for (auto& Table : Tables)
		{
			Table.Sample();
		}
	};
	for (int32 I = 0; I < 67; ++I)
	{
		AtLunch();
	}
	for (AMurimResidentActor* Person : Same)
	{
		const int32 Id = Person->GetPopulationId();
		CheckShoes(*this, *Person);
		const auto* Bowl = Person->GetThing(EMurimResidentThing::Bowl);
		const auto* Sticks = Person->GetThing(EMurimResidentThing::Chopsticks);
		const double Yaw = Person->GetAnim()->GetFace().StanceYawDeg;
		const double Sign = Id == 17 || Id == 174 ? 1.0 : -1.0;
		const auto* Mesh = Person->GetMesh();
		const double Left =
		    FVector::Dist(Mesh->GetSocketLocation(TEXT("hand_l")), Mesh->GetSocketLocation(TEXT("ik_hand_l")));
		const double Right =
		    FVector::Dist(Mesh->GetSocketLocation(TEXT("hand_r")), Mesh->GetSocketLocation(TEXT("ik_hand_r")));
		TestTrue(*FString::Printf(TEXT("%d eating towards table, turn %.1f, grips %.1f, %.1f"), Id, Yaw, Left, Right),
		         Person->GetMoves().GetMove() == EMove::Eat && Yaw * Sign > 22 && Bowl && Bowl->IsVisible() && Sticks &&
		             Sticks->IsVisible() && Left < 23 && Right < 23);
	}
	for (int32 I = 0; I < 600 && Tables.ContainsByPredicate([](const FTableWatch& T) { return !T.bReturned; }); ++I)
	{
		AtLunch();
	}
	for (const auto& Table : Tables)
	{
		Table.Check(*this);
	}
	CheckSweeping(*this, City, *Time);
	City.Mode->ReturnToTitle();
	Frames(2);
	TestNull(TEXT("No timetable on the title"), Lane->CurrentOrder(173));
	City.Mode->StartNewSession();
	Frames(4);
	TestEqual(TEXT("No duplicate copies"), City.Cast->CountResidents(), 27);
	TestTrue(TEXT("Reused the bed linen"), Linen == Lane->LinenForTest());
	for (AMurimResidentActor* Person : Same)
	{
		const int32 Id = Person->GetPopulationId();
		TestTrue(TEXT("The same actor and look with a fresh day"),
		         City.Cast->FindResident(Id) == Person && Person->GetLookId() == Id && Lane->CurrentOrder(Id));
	}
	return !HasAnyErrors();
}
#endif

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

TArray<FVector3f> Skin(USkeletalMeshComponent& Mesh, TArray<FMatrix44f>& Joints)
{
	const auto& Lod = Mesh.GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
	TArray<FVector3f> Points;
	USkeletalMeshComponent::ComputeSkinnedPositions(&Mesh, Points, Joints, Lod, *Lod.GetSkinWeightVertexBuffer());
	return Points;
}

TArray<FVector3f> Skin(USkeletalMeshComponent& Mesh)
{
	TArray<FMatrix44f> Joints;
	Mesh.CacheRefToLocalMatrices(Joints);
	return Skin(Mesh, Joints);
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

/** The rim is 5–6 cm from the centre. Check both tapering shafts in bowl space every
 * two thirds of a centimetre. The tips may dip into the rice inside that ring. */
double RimClearance(const FTransform& Bowl, const FTransform& Sticks)
{
	const FTransform InBowl = Sticks.GetRelativeTransform(Bowl);
	double Gap = MAX_dbl;
	for (int32 Point = 0; Point <= 36; ++Point)
	{
		const double Y = -8.5 + Point * (24.0 / 36.0);
		const double Spread =
		    Y <= 4.7 ? FMath::Lerp(0.86, 0.72, (Y + 8.5) / 13.2) : FMath::Lerp(0.72, 0.50, (Y - 4.7) / 10.8);
		for (const double Z : {-Spread, Spread})
		{
			const FVector V = InBowl.TransformPosition(FVector(0, Y, Z));
			Gap = FMath::Min(Gap, FMath::Max(FMath::Abs(V.Size2D() - 5.5) - 0.5, FMath::Abs(V.Z) - 2.5));
		}
	}
	return Gap - 0.73; // Shaft radius and half the sample spacing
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
	double RimCm = MAX_dbl;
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
		RimCm = FMath::Min(RimCm, RimClearance(Bowl->GetComponentTransform(), Sticks->GetComponentTransform()));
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
		Test.AddInfo(
		    FString::Printf(TEXT("Table %d clearance %.2f cm, %d samples, bowl %.2f cm, sticks %.2f cm, rim %.2f cm"),
		                    Person.GetPopulationId(), Clearance, Held, BowlCm, StickCm, RimCm));
		Test.TestTrue(TEXT("Both chopsticks clear the rim from pickup through the last bite and return"), RimCm > 0.0);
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

struct FHandover
{
	int32 Matched;
	int32 Count;
	double Farthest;

	bool Enough() const
	{
		return Count > 0 && Matched * 100 >= 99 * Count;
	}
};

/** Match the loose prop to the same vertices of the clothed character on adjacent frames. */
FHandover CompareGear(const USkeletalMeshComponent& Mesh, const UStaticMesh& Load, const FTransform& LooseAt,
                      const FTransform& WornAt, TConstArrayView<FVector3f> Worn)
{
	TSet<FIntVector> Loose;
	AddCut(Loose, Load);
	const int32 Count = Loose.Num();
	const auto& Lod = Mesh.GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
	const auto& Bind = Lod.StaticVertexBuffers.PositionVertexBuffer;
	double Farthest = 0;
	for (int32 Index = 0; Index < Worn.Num(); ++Index)
	{
		const FVector3f Point = Bind.VertexPosition(Index);
		if (Loose.Remove(BindKey(Point)))
		{
			const FVector Box = LooseAt.TransformPosition(FVector(Point));
			const FVector Harness = WornAt.TransformPosition(FVector(Worn[Index]));
			Farthest = FMath::Max(Farthest, FVector::Dist(Box, Harness));
		}
	}
	return {Count - Loose.Num(), Count, Farthest};
}

void CheckHarness(FAutomationTestBase& Test, const USkeletalMeshComponent& Mesh, const UStaticMesh& Load,
                  const FTransform& LooseAt, const FTransform& WornAt, TConstArrayView<FVector3f> Worn)
{
	const auto Match = CompareGear(Mesh, Load, LooseAt, WornAt, Worn);
	Test.AddInfo(FString::Printf(TEXT("Crate handover, %d of %d points matched, worst step %.2f cm"), Match.Matched,
	                             Match.Count, Match.Farthest));
	Test.TestTrue(TEXT("Crate and ropes meet the worn load"),
	              Match.Count > 3000 && Match.Count - Match.Matched < Match.Count / 100 && Match.Farthest < 4);
}

/** At breakfast the worn mesh goes away first. Compare the last worn frame with the first loose one. */
void CheckLowering(FAutomationTestBase& Test, AMurimResidentActor& Porter, const UStaticMeshComponent& Pack, int32 Hz,
                   TFunctionRef<void()> Frame)
{
	auto& Mesh = *Porter.GetMesh();
	for (int32 Index = 0; Index < Hz * 45; ++Index)
	{
		const auto& Body = Porter.GetMoves();
		if (Body.GetMove() == EMove::TakeOff && !Pack.IsVisible() &&
		    Body.GetSeconds() > 0.20 * Porter.GetAnim()->GetLengthSec(EMove::TakeOff))
		{
			const FTransform WornAt = Mesh.GetComponentTransform();
			const auto Worn = Skin(Mesh);
			Frame();
			if (Pack.IsVisible())
			{
				CheckHarness(Test, Mesh, *Pack.GetStaticMesh(), Pack.GetComponentTransform(), WornAt, Worn);
				return;
			}
		}
		else
		{
			Frame();
		}
	}
	Test.AddError(TEXT("Missed the crate coming off at breakfast"));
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
	double RopeGapCm = 0;
	double BoxAboveGripCm = -DBL_MAX;
	int32 Grips = 0;
	int32 Transfers = 0;
	int32 LastGrip = INDEX_NONE;
	int32 LastTransfer = INDEX_NONE;
	int32 Gripped[2] = {};
	int32 Guided[2] = {};
	FTransform WornAt;
	TArray<FMatrix44f> LastJoints;
	int32 Changes = 0;
	double ChangeCm = 0;
	double ChangePerFrame = 0;

	void WatchChange(const AMurimResidentActor& Person, const UStaticMeshComponent& Piece, double Dt)
	{
		auto& Mesh = *Person.GetMesh();
		const bool bOff = Piece.IsVisible();
		if (bOff && !LastJoints.IsEmpty())
		{
			const auto Match = CompareGear(Mesh, *Piece.GetStaticMesh(), Piece.GetComponentTransform(), WornAt,
			                               Skin(Mesh, LastJoints));
			RecordChange(Match, Dt);
		}
		else if (!bOff && bSeen)
		{
			RecordChange(CompareGear(Mesh, *Piece.GetStaticMesh(), Previous, Mesh.GetComponentTransform(), Skin(Mesh)),
			             Dt);
		}
		LastJoints.Reset();
		// Keep the previous bones only while lowering. Skin the full mesh once per transfer.
		if (!bOff && Person.GetMoves().GetMove() == EMove::TakeOff)
		{
			WornAt = Mesh.GetComponentTransform();
			Mesh.CacheRefToLocalMatrices(LastJoints);
		}
	}

	void RecordChange(const FHandover& Match, double Dt)
	{
		Changes += Match.Enough() ? 1 : 0;
		ChangeCm = FMath::Max(ChangeCm, Match.Farthest);
		ChangePerFrame = FMath::Max(ChangePerFrame, Match.Farthest / (60.0 * Dt));
	}

	void GuideCrate(const AMurimResidentActor& Person, const UStaticMesh& Shape, const FTransform& At)
	{
		const auto& Body = Person.GetMoves();
		const double Rise = Person.GetAnim()->GetPlayer().GetOutcome().PackPhase;
		if (Rise < 0.28 || Rise > 0.73)
		{
			return;
		}
		const auto& Mesh = *Person.GetMesh();
		const FVector Left =
		    FMath::Lerp(Mesh.GetSocketLocation(TEXT("middle_01_l")), Mesh.GetSocketLocation(TEXT("middle_03_l")), 0.8);
		// Use the mesh itself throughout. Only allow either hand once the rope slides to the knot.
		const bool bHeaving = Rise <= 0.55;
		const FVector Right =
		    FMath::Lerp(Mesh.GetSocketLocation(TEXT("middle_01_r")), Mesh.GetSocketLocation(TEXT("middle_03_r")), 0.8);
		double Gap = DBL_MAX;
		const auto& Points = Shape.GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
		for (uint32 Index = 0; Index < Points.GetNumVertices(); ++Index)
		{
			const FVector Local(Points.VertexPosition(Index));
			if (Local.Y > 12.0)
			{
				const FVector Rope = At.TransformPosition(Local);
				Gap = FMath::Min(Gap, FVector::DistSquared(Left, Rope));
				if (!bHeaving)
				{
					Gap = FMath::Min(Gap, FVector::DistSquared(Right, Rope));
				}
			}
		}
		const int32 Direction = Body.GetMove() == EMove::PutOn ? 0 : 1;
		int32& Serial = bHeaving ? LastGrip : LastTransfer;
		if (Serial != Body.GetSerial())
		{
			++(bHeaving ? Gripped : Guided)[Direction];
			Serial = Body.GetSerial();
		}
		if (bHeaving)
		{
			const FVector Box = At.TransformPosition(FVector(0.0, -25.0, 121.5));
			BoxAboveGripCm = FMath::Max(BoxAboveGripCm, Box.Z - Left.Z);
			FingerGapCm = FMath::Max(FingerGapCm, FMath::Sqrt(Gap));
			++Grips;
		}
		else
		{
			RopeGapCm = FMath::Max(RopeGapCm, FMath::Sqrt(Gap));
			++Transfers;
		}
	}

	void Sample(const AMurimResidentActor& Person, double Dt)
	{
		const auto* Piece = Person.GetThing(Thing);
		if (Piece)
		{
			WatchChange(Person, *Piece, Dt);
		}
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
			GuideCrate(Person, *Shape, Now);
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
		Test.AddInfo(FString::Printf(TEXT("%s %d worn mesh changes, largest %.2f cm (%.2f cm per 1/60 s)"), *Item,
		                             Changes, ChangeCm, ChangePerFrame));
		// A rigid basket or pack has a small fixed difference at the straps even as Dt tends to zero.
		const bool bBack = Thing == EMurimResidentThing::Load;
		Test.TestTrue(Item + TEXT(" stays in place as the worn mesh changes"),
		              Changes == Lifts + Drops - 1 && (bBack ? ChangeCm < 6.0 : ChangePerFrame < 3.5));
		if (bCrate)
		{
			Test.AddInfo(FString::Printf(TEXT("Crate rope, %d grips, largest gap %.2f cm, box at least %.2f cm below, "
			                                  "%d transfer samples, largest distance to strand %.2f cm"),
			                             Grips, FingerGapCm, -BoxAboveGripCm, Transfers, RopeGapCm));
			Test.TestTrue(Who + TEXT(" guides the crate by its rope"), Gripped[0] == Lifts && Gripped[1] == Drops - 1 &&
			                                                               FingerGapCm < 2.0 && BoxAboveGripCm < 0.0 &&
			                                                               StepCm < 10.0);
			Test.TestTrue(Who + TEXT(" follows the rope as the shoulder takes the weight"),
			              Guided[0] == Lifts && Guided[1] == Drops - 1 && RopeGapCm < 4.0);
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

/** Every worker should use their hands, finish the last stroke and rest before starting again. */
struct FWorkWatch
{
	FVector Start[2];
	double Period = 0.0;
	double Elapsed = 0.0;
	double Excursion = 0.0;
	double Pause = 0.0;
	int32 Batches = 0;
	int32 Incomplete = 0;
	int32 Frozen = 0;
	int32 NoRest = 0;
	double CloseWorkSec = 0.0;
	double WatchingSec = 0.0;
	double LowestThread = 0.0;
	double HighestThread = 0.0;
	int32 FlatThread = 0;

	void Sample(const AMurimResidentActor& Person, const FTransform& Left, const FTransform& Right, double Dt)
	{
		if (Person.GetMoves().GetMove() != EMove::Work)
		{
			if (Period > 0.0)
			{
				const int32 Cycles = FMath::RoundToInt32(Elapsed / Period);
				Incomplete += Cycles < 1 || Cycles > 3 || FMath::Abs(Elapsed - Cycles * Period) > 0.051;
				Frozen += Excursion < 3.0;
				FlatThread += Person.GetLookId() == 174 && HighestThread - LowestThread < 9.0;
				++Batches;
				Period = 0.0;
			}
			Pause += Dt;
			return;
		}
		if (Period == 0.0)
		{
			NoRest += Batches > 0 && Pause < 2.9;
			Pause = 0.0;
			Period = Person.GetAnim()->GetLengthSec(EMove::Work);
			Excursion = 0.0;
			Start[0] = Left.GetLocation();
			Start[1] = Right.GetLocation();
			LowestThread = HighestThread = Start[0].Z - Start[1].Z;
		}
		Elapsed = Person.GetMoves().GetSeconds();
		if (Person.GetLookId() == 174)
		{
			const double Tilt = Left.GetLocation().Z - Right.GetLocation().Z;
			LowestThread = FMath::Min(LowestThread, Tilt);
			HighestThread = FMath::Max(HighestThread, Tilt);
		}
		if (Person.GetLookId() == 19 || Person.GetLookId() == 174)
		{
			CloseWorkSec += Dt;
			const auto& Gaze = Person.GetAnim()->GetGaze();
			if (Gaze.bFollowsTarget && Gaze.HeadPitchDeg < -3.0)
			{
				WatchingSec += Dt;
			}
		}
		Excursion = FMath::Max3(Excursion, FVector::Dist(Left.GetLocation(), Start[0]),
		                        FVector::Dist(Right.GetLocation(), Start[1]));
	}

	void Check(FAutomationTestBase& Test, const FString& Who) const
	{
		Test.TestTrue(FString::Printf(TEXT("%s finished %d work batches, %d cut short, %d still, %d without rest"),
		                              *Who, Batches, Incomplete, Frozen, NoRest),
		              Batches > 0 && Incomplete == 0 && Frozen == 0 && NoRest == 0);
		Test.AddInfo(FString::Printf(TEXT("%s completed %d work batches, watched handwork %.1f of %.1f s"), *Who,
		                             Batches, WatchingSec, CloseWorkSec));
		Test.TestTrue(Who + TEXT(" attends to the pot or thread"), WatchingSec >= 0.75 * CloseWorkSec);
		Test.TestEqual(Who + TEXT(" work batches without tipping the thread"), FlatThread, 0);
	}
};

/** A hand should stay planted while both feet are up, in both directions across the bed edge.
 * The finger joint sits about two centimetres above the linen, 62 cm above the floor. */
struct FBedWatch
{
	FVector Finger = FVector::ZeroVector;
	double Held = 0.0;
	double Longest = 0.0;
	double CuffHeight = MAX_dbl;
	int32 Braced = 0;
	int32 Turns = 0;
	bool bTurning = false;

	void Sample(const AMurimResidentActor& Person, double LowerAnkle, double Dt)
	{
		const EMove Move = Person.GetMoves().GetMove();
		if (Move != EMove::GetUp && Move != EMove::LieDown)
		{
			if (bTurning)
			{
				Braced += Longest >= 0.45;
				++Turns;
				bTurning = false;
				Held = Longest = 0.0;
			}
			return;
		}
		// Jin's sleeve used to hang through the lip of the pad and jump as it crossed
		// the limit of the material's contact correction. Sample before that correction.
		const double Elapsed = Person.GetMoves().GetSeconds();
		if (Person.GetPopulationId() == 170 && (Move == EMove::GetUp ? Elapsed > 3.4 : Elapsed < 0.6))
		{
			auto& Mesh = *Person.GetMesh();
			const auto& Lod = Mesh.GetSkeletalMeshAsset()->GetResourceForRendering()->LODRenderData[0];
			const auto& Bind = Lod.StaticVertexBuffers.PositionVertexBuffer;
			const TArray<FVector3f> Points = Skin(Mesh);
			const FVector Scale = Mesh.GetComponentTransform().GetScale3D();
			for (int32 Index = 0; Index < Points.Num(); ++Index)
			{
				const FVector3f Rest = Bind.VertexPosition(Index);
				if (Rest.X > 40 && Rest.Z > 70) // Left forearm and cuff in the bind pose.
				{
					// The pad edge sits 32.3 cm behind the mesh origin, along the bed's long side.
					const FVector Here = Scale * FVector(Points[Index]);
					if (FMath::Abs(Here.Y + 32.3) < 3.0)
					{
						CuffHeight = FMath::Min(CuffHeight, Here.Z);
					}
				}
			}
		}
		const FVector Tip = Person.GetMesh()->GetSocketLocation(TEXT("middle_03_r"));
		const double Floor = Person.GetActorLocation().Z;
		const bool bOverPad = LowerAnkle > Floor + 40 && FMath::Abs(Tip.Z - Floor - 64.5) < 2.5;
		Held = bTurning && bOverPad && FVector::Dist(Tip, Finger) < 2.0 * Dt ? Held + Dt : 0.0;
		Longest = FMath::Max(Longest, Held);
		Finger = Tip;
		bTurning = true;
	}
};

/** Watch the evaluated skeleton between clock ticks. A continuous root path alone can hide an
 * elbow flip, a one-frame change to idle at a waypoint or a hand jumping across the table. */
struct FPoseWatch
{
	static constexpr int32 Count = 10;
	FTransform Before[Count];
	FWorkWatch Work;
	FBedWatch Bed;
	bool bSeen = false;
	bool bWalked = false;
	double OffSec = 0.0;
	int32 Hitches = 0;
	double Torso = 0.0;
	double Head = 0.0;
	double Arm = 0.0;
	double ArmStep = 0.0;
	double Wrist = 0.0;
	double Ankle = 0.0;
	double Knee = 0.0;

	void Sample(const AMurimResidentActor& Person, double Dt)
	{
		const bool bGait = MurimResidentMoves::IsGait(Person.GetMoves().GetClip());
		Hitches += bGait && bWalked && OffSec > 0.0 && OffSec < 0.15;
		bWalked |= bGait;
		OffSec = bGait ? 0.0 : OffSec + Dt;
		static const FName Joints[Count] = {TEXT("pelvis"),     TEXT("head"),       TEXT("hand_l"), TEXT("hand_r"),
		                                    TEXT("lowerarm_l"), TEXT("lowerarm_r"), TEXT("foot_l"), TEXT("foot_r"),
		                                    TEXT("calf_l"),     TEXT("calf_r")};
		for (int32 Index = 0; Index < Count; ++Index)
		{
			const FTransform Now = Person.GetMesh()->GetSocketTransform(Joints[Index]);
			if (bSeen)
			{
				const FTransform& Was = Before[Index];
				const double Scale = 1.0 / (60.0 * Dt);
				double& Peak = Index < 2 ? Torso : Index < 6 ? Arm : Index < 8 ? Ankle : Knee;
				const double Step = FVector::Dist(Was.GetLocation(), Now.GetLocation());
				Peak = FMath::Max(Peak, Step * Scale);
				if (Index >= 2 && Index < 6)
				{
					ArmStep = FMath::Max(ArmStep, Step);
				}
				if (Index >= 1 && Index <= 3)
				{
					const double Turn = Was.GetRotation().AngularDistance(Now.GetRotation());
					double& Angle = Index == 1 ? Head : Wrist;
					Angle = FMath::Max(Angle, FMath::RadiansToDegrees(Turn) * Scale);
				}
			}
			Before[Index] = Now;
		}
		Work.Sample(Person, Before[2], Before[3], Dt);
		Bed.Sample(Person, FMath::Min(Before[6].GetLocation().Z, Before[7].GetLocation().Z), Dt);
		bSeen = true;
	}

	void Check(FAutomationTestBase& Test, const FString& Who) const
	{
		Test.AddInfo(FString::Printf(
		    TEXT("%s per 1/60 s, torso %.2f cm, head %.2f deg, arm %.2f cm, wrist %.2f deg, ankle %.2f cm, "
		         "knee %.2f cm, worst arm step %.2f cm, %d short stops"),
		    *Who, Torso, Head, Arm, Wrist, Ankle, Knee, ArmStep, Hitches));
		Work.Check(Test, Who);
		Test.TestTrue(Who + TEXT(" keeps walking across route joins"), bWalked && Hitches == 0);
		Test.TestTrue(Who + TEXT(" turns to the next focus smoothly"), Head > 0 && Head < 10);
		Test.TestTrue(Who + TEXT(" reaches and releases without a snap"),
		              Wrist > 0 && Wrist < 25 && Arm < 10 && ArmStep < 20);
		Test.TestTrue(Who + TEXT(" keeps a continuous stride"),
		              Torso > 0 && Torso < 7 && Ankle > 0 && Ankle < 12 && Knee > 0 && Knee < 12);
	}
};

struct FTrace
{
	FPoseWatch Pose;
	TOptional<MurimResidentFeet::FFeetWatch> Feet;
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
			Trace.Feet.Emplace(*Trace.Person);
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
				if (bLive)
				{
					Traces[Index].Pose.Sample(*Traces[Index].Person, FrameSec);
					Traces[Index].Feet->Sample(FrameSec);
				}
				for (auto& Item : Traces[Index].Gear)
				{
					Item.Sample(*Traces[Index].Person, FrameSec);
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
		if (bLive)
		{
			Trace.Pose.Check(Test, Who);
			const auto& Bed = Trace.Pose.Bed;
			if (Trace.Person->GetPopulationId() == 170)
			{
				Test.TestTrue(
				    *FString::Printf(TEXT("Silk cuff clears the pad edge, lowest point %.2f cm"), Bed.CuffHeight),
				    Bed.CuffHeight < MAX_dbl && Bed.CuffHeight > 62.1);
			}
			Test.TestTrue(Who + TEXT(" braces on the pad at every lying turn"),
			              Bed.Turns >= 2 && Bed.Braced == (Trace.Person->GetMoveFacts().bDoze ? 0 : Bed.Turns));
			Trace.Feet->Check(Test, Who, 12.0);
			Test.TestTrue(Who + TEXT(" holds each foot across frames and always has support during a gait"),
			              Trace.Feet->WalkingPlants[0] > 0 && Trace.Feet->WalkingPlants[1] > 0 &&
			                  Trace.Feet->Unsupported == 0);
			Test.AddInfo(
			    FString::Printf(TEXT("%s %d plants, max slide %.4f cm, twist %.4f degrees, ground gap %.4f cm"), *Who,
			                    Trace.Feet->Plants, Trace.Feet->SlideCm, Trace.Feet->TwistDeg, Trace.Feet->GapCm));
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
		double BeforePalm = MAX_dbl;
		double ApproachYaw = Porter->GetActorRotation().Yaw;
		double HeadLead = 0.0;
		double TurnToLeaf = 0.0;
		double PeakSpeed = 0;
		double PeakSwing = 0;
		double LowHip = MAX_dbl;
		double HighHip = 0;
		MurimResidentFeet::FFeetWatch FeetWatch(*Porter);
		int32 Peak = 0;
		bool bOpened = false;
		const auto& Door = Gate->GetDoorModel();
		for (int32 Index = 0; Index < Hz * 30; ++Index)
		{
			const bool bClosed = Door.IsFullyClosed();
			const FVector BeforeStep = Porter->GetActorLocation();
			const FVector Back = Mesh.GetBoneLocation(TEXT("spine_01"));
			const double Angle = Gate->GetSecondaryLeafPivot()->GetRelativeRotation().Yaw;
			const bool bLoose = Pack->IsVisible();
			const FTransform Before = Pack->GetComponentTransform();
			if (bClosed && Porter->GetMoves().GetMove() == EMurimResidentMove::DoorPull)
			{
				const auto& Reach = Porter->GetAnim()->GetReach();
				const FVector Base = Porter->GetActorLocation();
				const FVector PreviousHand =
				    Mesh.GetBoneLocation(Reach.bLeft ? TEXT("middle_01_l") : TEXT("middle_01_r"));
				const FVector Target = Mesh.GetComponentTransform().TransformPosition(Reach.PalmCm);
				double Turned = 0.0;
				BeforePalm =
				    FVector::Dist(PreviousHand, Gate->PalmOnLeaf(Base, Reach.bLeft, Target.Z - Base.Z, 0, Turned));
			}
			Frame();
			FeetWatch.Sample(1.0 / Hz);
			if (bClosed && !bOpened && FVector::DistSquared2D(BeforeStep, Porter->GetActorLocation()) > 0.001)
			{
				ApproachYaw = Porter->GetActorRotation().Yaw;
				HeadLead = Porter->GetAnim()->GetGaze().HeadYawDeg;
			}
			if (Porter->GetMoves().GetMove() == EMurimResidentMove::DoorPull)
			{
				const double Pivot = FMath::FindDeltaAngleDegrees(ApproachYaw, Porter->GetActorRotation().Yaw);
				TurnToLeaf = FMath::Max(TurnToLeaf, FMath::Abs(Pivot));
				const double Hip = Mesh.GetBoneLocation(TEXT("pelvis")).Z - Porter->GetActorLocation().Z;
				LowHip = FMath::Min(LowHip, Hip);
				HighHip = FMath::Max(HighHip, Hip);
			}
			if (bLoose && !Pack->IsVisible())
			{
				MurimLaneFollow::CheckHarness(*this, Mesh, *Pack->GetStaticMesh(), Before, Mesh.GetComponentTransform(),
				                              MurimLaneFollow::Skin(Mesh));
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
		AddInfo(FString::Printf(TEXT("Orchard arrival %.1f degrees to turn, hip travel %.2f cm"), TurnToLeaf,
		                        HighHip - LowHip));
		TestTrue(TEXT("Already turning to the door on arrival"), TurnToLeaf < 100.0);
		AddInfo(FString::Printf(TEXT("Orchard head lead on the last moving step %.1f degrees"), HeadLead));
		TestTrue(TEXT("Looks to the right before turning at the door"), HeadLead > 12.0);
		TestFalse(TEXT("Leaves the door behind after the crossing"), Porter->GetAnim()->GetGaze().bFollowsTarget);
		TestTrue(TEXT("Fully opened and closed"), bOpened && Door.IsFullyClosed());
		AddInfo(
		    FString::Printf(TEXT("Orchard motion spine %.1f cm/s, fastest ankle %.2f cm per 1/60 s, swing %.1f deg/s"),
		                    PeakSpeed, FeetWatch.PopCm, PeakSwing));
		TestTrue(TEXT("The leaves follow the 105 degree swing over 0.55 s"), PeakSwing <= 105.0 / 0.55 + 0.1);
		TestTrue(*FString::Printf(TEXT("The carrier steps in without lunging, hip travel %.2f cm"), HighHip - LowHip),
		         HighHip >= LowHip && HighHip - LowHip < 10);
		TestTrue(TEXT("The loaded retreat remains a step"), PeakSpeed < 200 && FeetWatch.PopCm < 10.0);
		AddInfo(FString::Printf(TEXT("Last closed leaf to hand %.2f cm"), BeforePalm));
		TestTrue(TEXT("The hand preceded the opening"), BeforePalm < 6.0 && Palm < 6.0);
		TestTrue(TEXT("The opening leaves cleared the carrier"), Clearance > 15.0 && Peak == 0);
		Time->ForceClockState(1, EMurimSeason::Spring, 3, 9000);
		Frame();
		MurimLaneFollow::CheckLowering(*this, *Porter, *Pack, Hz, Frame);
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

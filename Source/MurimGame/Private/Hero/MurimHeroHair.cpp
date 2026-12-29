#include "Hero/MurimHeroHair.h"

namespace
{
constexpr double GHairGravityCmPerSec2 = 980.0;
constexpr double GCarriedShare = 0.9; // Of the weight of hair that lies on her back
constexpr double GAirPerSec = 4.5;    // Drag, per unit of speed through the air. About 30 degrees off at a sprint
constexpr double GBodyShare = 0.2;    // How much of the body's own change of speed the hair feels
constexpr double GMaxBodyPull = 300.0;
constexpr double GMaxPull = 3400.0;
constexpr double GStiffness = 75.0;     // Per second squared, toward the combed shape
constexpr double GDampingPerSec = 17.0; // Over critical, so it follows softly and hardly swings through
constexpr double GSpringyCm =
    40.0; // As far off as this, or as its distance from the root, the pull home is twice as strong
constexpr double GBendStiffness = 4000.0;    // Against one joint bending alone. A push on the end moves the whole lock
constexpr double GBendDampingPerSec = 320.0; // Streaming locks meet her arms in a turn and must not flick there
constexpr double GMoveShare = 0.1;           // How much of a lean, a nod or a stride the ends are left behind by
constexpr double GTurnShare = 1.1;           // And of a turn to another heading
constexpr double GTurningDegPerSec = 200.0;  // From here on all her yaw is a turn, the twist of the chest too
constexpr double GTurnFadeSec = 0.03;
// The stride turns her back from side to side, and the air takes the streaming ends along, a little late.
constexpr double GSwayShare = 7.0;
constexpr double GMaxSwayCmPerSec2 = 12000.0;
constexpr double GMostSwayPull = 2700.0; // As at a sprint
constexpr double GFlingShare = 12.0;     // Of the pull that throws the hair outward as she whips round
constexpr double GFaceShare = 0.1;       // Of it and of the wave, for the short locks beside her face
constexpr double GHeadwindShare = 0.3;   // Of the air that would blow hair over her shoulders as she turns back
constexpr double GWaveSec = 0.05;        // A wave needs about this long for each half of a lock
constexpr double GPulseShare = 1.6;      // How much of the bounce of her head the streaming hair feels
constexpr double GPulseSec = 0.05;
constexpr double GFlingFadeSec = 0.1;
constexpr double GMostFling = 7500.0;
constexpr double GMostTrailCm = 50.0;    // No end is left behind further than this
constexpr double GSideBySideCm = 13.0;   // Strands combed closer than this belong to one mass
constexpr double GSideStiffness = 300.0; // Between them
constexpr double GSideDampingPerSec = 16.0;
constexpr double GNearCm = 18.0;         // Of her body, where the hair begins to make way
constexpr double GApproachPerSec = 24.0; // It may close this share of the distance left in a second
constexpr double GMostPushCmPerSec = 260.0;
constexpr double GTouchSoftness = 0.05; // Caught between two parts of her it yields to both a little
constexpr int32 GTouchRounds = 5;
constexpr double GMostBackShare = 0.92; // Of the combed shape. The little left lets a nod reach the tips
constexpr double GMostSlant = 0.6;      // How steeply it may run toward the back or away from it
constexpr double GTakenUp = 0.4;        // Of the way it is off its place there, by every link
constexpr double GNeckOverCm = 13.0;    // Height over which the hair passes from the head to the back
constexpr double GChestToCm = 8.0;      // Below the shoulders the chest carries it this far, then the waist takes over
constexpr double GWaistOverCm = 16.0;
constexpr double GBehindCm = 3.0;
constexpr double GFreeAheadCm = 2.0; // A lock of the back comes forward no further than this
constexpr int32 GSetDownSteps = 72;
constexpr int32 GMaxSubsteps = 12; // Past a tenth of a second the rest of the time is dropped

FVector NearestOnSegment(const FVector& Point, const FVector& A, const FVector& B)
{
	const FVector Along = B - A;
	const double Length2 = Along.SizeSquared();
	const double Alpha = Length2 < UE_DOUBLE_SMALL_NUMBER
	                         ? 0.0
	                         : FMath::Clamp(FVector::DotProduct(Point - A, Along) / Length2, 0.0, 1.0);
	return A + Along * Alpha;
}

/** hair_back_03 belongs to the chain hair_back. */
bool SplitName(const FString& Name, FString& OutChain, int32& OutNumber)
{
	int32 Cut = INDEX_NONE;
	if (!Name.StartsWith(TEXT("hair_"), ESearchCase::CaseSensitive) || !Name.FindLastChar(TEXT('_'), Cut) || Cut < 5)
	{
		return false;
	}
	OutChain = Name.Left(Cut);
	return LexTryParseString(OutNumber, *Name.Mid(Cut + 1));
}
} // namespace

void FMurimHeroHair::AddCapsule(const FMurimHeroRig& Rig, const TCHAR* Bone, const FVector& A, const FVector& B,
                                double RadiusCm)
{
	const int32 Found = Rig.Find(Bone);
	if (Found == INDEX_NONE || !ensureMsgf(Capsules.Num() < MaxCapsules, TEXT("No room for the capsule on %s"), Bone))
	{
		return;
	}
	const FQuat Face = MurimHeroMath::YawQuat(Rig.ForwardYawDeg);
	FCapsule& Capsule = Capsules.AddDefaulted_GetRef();
	Capsule.Bone = Found;
	Capsule.FromOffset = Rig.RefComponent[Found].InverseTransformPosition(Face.RotateVector(A));
	Capsule.ToOffset = Rig.RefComponent[Found].InverseTransformPosition(Face.RotateVector(B));
	Capsule.RadiusCm = RadiusCm;
	Capsule.bArm = FCString::Strstr(Bone, TEXT("arm_")) != nullptr;
}

/**
 * Fitted to the skin of her model, which is broad and flat across the back, and then 2.5 cm larger, because the strands
 * reach that much nearer to the skin than the joints inside them.
 */
void FMurimHeroHair::AddCapsules(const FMurimHeroRig& Rig)
{
	Capsules.Reset();
	AddCapsule(Rig, TEXT("head"), {0.5, 0.0, 151.5}, {-1.0, 0.0, 159.4}, 9.0);
	AddCapsule(Rig, TEXT("neck_01"), {-1.2, -0.3, 137.0}, {0.5, -0.3, 146.0}, 6.0);
	AddCapsule(Rig, TEXT("upperarm_l"), {-1.0, -14.6, 127.0}, {-1.0, -28.0, 108.0}, 4.8);
	AddCapsule(Rig, TEXT("upperarm_r"), {-1.0, 14.0, 127.0}, {-1.0, 27.4, 108.0}, 4.8);
	AddCapsule(Rig, TEXT("lowerarm_l"), {-1.0, -28.6, 107.0}, {4.0, -46.5, 82.0},
	           6.7); // Elbows swing back past the tips
	AddCapsule(Rig, TEXT("lowerarm_r"), {-1.0, 28.0, 107.0}, {4.0, 46.0, 82.0}, 6.7);
	AddCapsule(Rig, TEXT("pelvis"), {1.0, -7.5, 93.0}, {1.0, 6.9, 93.0}, 11.0);
	AddCapsule(Rig, TEXT("spine_01"), {2.0, -6.3, 101.0}, {2.0, 5.7, 101.0}, 9.0);
	AddCapsule(Rig, TEXT("spine_03"), {1.5, -5.8, 109.0}, {1.5, 5.2, 109.0}, 9.5);
	AddCapsule(Rig, TEXT("spine_05"), {0.0, -6.8, 117.0}, {0.0, 6.2, 117.0}, 9.5);
	AddCapsule(Rig, TEXT("spine_05"), {0.0, -7.3, 124.0}, {0.0, 6.7, 124.0}, 10.3);
	AddCapsule(Rig, TEXT("spine_05"), {-1.0, -7.5, 130.0}, {-1.0, 6.9, 130.0}, 7.5);
	// The slope from the neck to the shoulder. Hair that sweeps round in a turn comes to lie across it.
	AddCapsule(Rig, TEXT("spine_05"), {-2.2, -2.2, 140.4}, {-2.2, -14.0, 127.5}, 7.1);
	AddCapsule(Rig, TEXT("spine_05"), {-2.2, 1.6, 140.4}, {-2.2, 13.4, 127.5}, 7.1);
	MoveCapsules(Rig.RefComponent);
	TakeOver(1.0);
	Place(1.0);
}

void FMurimHeroHair::AddChain(const FMurimHeroRig& Rig, const TArray<TPair<int32, int32>>& Joints)
{
	FChain& Chain = Chains.AddDefaulted_GetRef();
	for (const TPair<int32, int32>& Joint : Joints)
	{
		Chain.Bones.Add(Joint.Value);
	}
	const FTransform& End = Rig.RefComponent[Chain.Bones.Last()];
	const int32 Count = Chain.Bones.Num();
	const FVector Onward = Count > 1 ? End.GetLocation() - Rig.RefComponent[Chain.Bones[Count - 2]].GetLocation()
	                                 : FVector(0.0, 0.0, -6.0);
	Chain.TipLocal = End.InverseTransformVector(Onward);
	Chain.Points.SetNum(Count + 1);
}

void FMurimHeroHair::LinkPair(int32 A, int32 B)
{
	const int32 Count = FMath::Min(Chains[A].Points.Num(), Chains[B].Points.Num());
	for (int32 Point = 1; Point < Count; ++Point)
	{
		const double Apart = FVector::Dist(Chains[A].Points[Point].RestCm, Chains[B].Points[Point].RestCm);
		if (Apart > 1.0 && Apart < GSideBySideCm)
		{
			Links.Add(FLink{A, B, Point});
		}
	}
}

void FMurimHeroHair::FindLinks()
{
	Links.Reset();
	for (int32 A = 0; A < Chains.Num(); ++A)
	{
		for (int32 B = A + 1; B < Chains.Num(); ++B)
		{
			LinkPair(A, B);
		}
	}
}

/** Hair combed closer than a capsule's surface keeps its own distance and is not pushed off it. */
void FMurimHeroHair::FindRooms(FChain& Chain) const
{
	for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
	{
		FPoint& Point = Chain.Points[Index];
		const FVector Middle = 0.5 * (Point.RestCm + Chain.Points[Index - 1].RestCm);
		for (int32 Slot = 0; Slot < Capsules.Num(); ++Slot)
		{
			const FCapsule& Capsule = Capsules[Slot];
			const auto RoomAt = [&Capsule](const FVector& At)
			{
				return FMath::Min(Capsule.RadiusCm,
				                  FVector::Dist(At, NearestOnSegment(At, Capsule.NewA, Capsule.NewB)));
			};
			Point.Room[Slot] = RoomAt(Point.RestCm);
			Point.LinkRoom[Slot] = RoomAt(Middle);
		}
	}
}

/**
 * Pull home, damping and stiffness against bending, all solved together for the end of the step. That is one matrix for
 * the whole life of the chain, so a step is a multiplication and stays stable however stiff the lock is.
 */
void FMurimHeroHair::FindGive(FChain& Chain)
{
	const int32 Count = Chain.Points.Num() - 1;
	TArray<double> Whole;
	Whole.Init(0.0, Count * Count);
	Chain.Give.Init(0.0, Count * Count);
	for (int32 Index = 0; Index < Count; ++Index)
	{
		Whole[Index * Count + Index] = 1.0 + GDampingPerSec * StepSec + GStiffness * StepSec * StepSec;
		Chain.Give[Index * Count + Index] = 1.0;
	}
	const double Bend = GBendDampingPerSec * StepSec + GBendStiffness * StepSec * StepSec;
	for (int32 Joint = 0; Joint + 1 < Count; ++Joint) // Of three neighbours the middle one belongs half-way
	{
		const double Shares[3] = {1.0, -2.0, 1.0};
		for (int32 Row = Joint == 0 ? 1 : 0; Row < 3; ++Row)
		{
			for (int32 Column = Joint == 0 ? 1 : 0; Column < 3; ++Column)
			{
				Whole[(Joint - 1 + Row) * Count + Joint - 1 + Column] += Bend * Shares[Row] * Shares[Column];
			}
		}
	}
	for (int32 Pivot = 0; Pivot < Count; ++Pivot) // Symmetric with a heavy diagonal, so no rows need to change places
	{
		const double Scale = 1.0 / Whole[Pivot * Count + Pivot];
		for (int32 Column = 0; Column < Count; ++Column)
		{
			Whole[Pivot * Count + Column] *= Scale;
			Chain.Give[Pivot * Count + Column] *= Scale;
		}
		for (int32 Row = 0; Row < Count; ++Row)
		{
			const double Share = Row == Pivot ? 0.0 : Whole[Row * Count + Pivot];
			for (int32 Column = 0; Column < Count; ++Column)
			{
				Whole[Row * Count + Column] -= Share * Whole[Pivot * Count + Column];
				Chain.Give[Row * Count + Column] -= Share * Chain.Give[Pivot * Count + Column];
			}
		}
	}
}

void FMurimHeroHair::Init(const FMurimHeroRig& Rig)
{
	Chains.Reset();
	bSettled = false;
	Owed = 0.0;
	TMap<FString, TArray<TPair<int32, int32>>> Found;
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		FString Name;
		int32 Number = 0;
		if (SplitName(Rig.Names[Bone].ToString(), Name, Number))
		{
			Found.FindOrAdd(Name).Emplace(Number, Bone);
		}
	}
	AddCapsules(Rig);
	for (TPair<FString, TArray<TPair<int32, int32>>>& Row : Found)
	{
		Row.Value.Sort([](const TPair<int32, int32>& A, const TPair<int32, int32>& B) { return A.Key < B.Key; });
		AddChain(Rig, Row.Value);
	}
	TArray<FTransform> Component = Rig.RefComponent;
	Chest = Rig.Find(TEXT("spine_05"));
	Waist = Rig.Find(TEXT("spine_03"));
	FindRest(Rig, Rig.RefLocal, Component);
	Comb(Rig);
	FindLinks();
	for (FChain& Chain : Chains)
	{
		for (int32 Index = 0; Index < Chain.Points.Num(); ++Index)
		{
			FPoint& Point = Chain.Points[Index];
			Point.Depth = static_cast<double>(Index) / (Chain.Points.Num() - 1);
			Point.LengthCm = Index == 0 ? 0.0 : FVector::Dist(Point.RestCm, Chain.Points[Index - 1].RestCm);
			Point.ReachCm = Index == 0 ? 0.0 : Chain.Points[Index - 1].ReachCm + Point.LengthCm;
		}
		FindRooms(Chain);
		FindGive(Chain);
	}
}

void FMurimHeroHair::MarkBones(const FMurimHeroRig& Rig, TArray<uint8>& InOutDirty) const
{
	for (const FChain& Chain : Chains)
	{
		for (const int32 Bone : Chain.Bones)
		{
			if (InOutDirty.IsValidIndex(Bone))
			{
				InOutDirty[Bone] = 1;
			}
		}
	}
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const int32 Parent = Rig.Parents[Bone];
		if (Parent != INDEX_NONE && InOutDirty[Parent] != 0)
		{
			InOutDirty[Bone] = 1;
		}
	}
}

/** Notes where every point lies on her back as she is combed, and which chains hang behind her. */
void FMurimHeroHair::Comb(const FMurimHeroRig& Rig)
{
	if (Chest == INDEX_NONE || Waist == INDEX_NONE || Rig.UpperArms[0] == INDEX_NONE || Rig.UpperArms[1] == INDEX_NONE)
	{
		Chest = INDEX_NONE;
		return; // No back to lie on. The hair rides with the head alone
	}
	NewShoulders = FindShoulders(Rig, Rig.RefComponent);
	const FVector Between =
	    0.5 * (Rig.RefComponent[Rig.UpperArms[0]].GetLocation() + Rig.RefComponent[Rig.UpperArms[1]].GetLocation());
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			const double Below = Between.Z - Point.RestCm.Z;
			Point.OnChest = Rig.RefComponent[Chest].InverseTransformPosition(Point.RestCm);
			Point.OnWaist = Rig.RefComponent[Waist].InverseTransformPosition(Point.RestCm);
			Point.ChestShare = 1.0 - MurimHeroMath::Ease((Below - GChestToCm) / GWaistOverCm);
			Point.BackShare = GMostBackShare * MurimHeroMath::Ease((Below + GNeckOverCm) / (GNeckOverCm + 6.0));
		}
		Chain.bBehind = FVector::DotProduct(Chain.Points.Last().RestCm - Between, NewShoulders.Ahead) < -GBehindCm;
	}
}

FMurimHeroHair::FShoulderLine FMurimHeroHair::FindShoulders(const FMurimHeroRig& Rig,
                                                            const TArray<FTransform>& Component) const
{
	const FQuat Turned = Component[Chest].GetRotation() * Rig.RefComponent[Chest].GetRotation().Inverse();
	FShoulderLine Line;
	Line.Ahead = Turned.RotateVector(MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetForwardVector());
	Line.HeadCm = Component[Rig.Head != INDEX_NONE ? Rig.Head : Chest].GetLocation();
	return Line;
}

void FMurimHeroHair::MoveCapsules(const TArray<FTransform>& Component)
{
	for (FCapsule& Capsule : Capsules)
	{
		Capsule.NewA = Component[Capsule.Bone].TransformPosition(Capsule.FromOffset);
		Capsule.NewB = Component[Capsule.Bone].TransformPosition(Capsule.ToOffset);
	}
}

/** The hair has caught up this share of the way from the old body to the new one. The rest stays for the next step. */
void FMurimHeroHair::TakeOver(double Share)
{
	for (FCapsule& Capsule : Capsules)
	{
		Capsule.OldA = FMath::Lerp(Capsule.OldA, Capsule.NewA, Share);
		Capsule.OldB = FMath::Lerp(Capsule.OldB, Capsule.NewB, Share);
	}
	OldShoulders.Ahead = FMath::Lerp(OldShoulders.Ahead, NewShoulders.Ahead, Share).GetSafeNormal();
	OldShoulders.HeadCm = FMath::Lerp(OldShoulders.HeadCm, NewShoulders.HeadCm, Share);
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			Point.OldRestCm = FMath::Lerp(Point.OldRestCm, Point.RestCm, Share);
		}
	}
}

void FMurimHeroHair::Place(double Alpha)
{
	for (FCapsule& Capsule : Capsules)
	{
		Capsule.LastA = Capsule.A;
		Capsule.LastB = Capsule.B;
		Capsule.A = FMath::Lerp(Capsule.OldA, Capsule.NewA, Alpha);
		Capsule.B = FMath::Lerp(Capsule.OldB, Capsule.NewB, Alpha);
	}
	LastShoulders = Shoulders;
	Shoulders.Ahead = FMath::Lerp(OldShoulders.Ahead, NewShoulders.Ahead, Alpha).GetSafeNormal();
	Shoulders.HeadCm = FMath::Lerp(OldShoulders.HeadCm, NewShoulders.HeadCm, Alpha);
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			Point.LastCombCm = Point.CombCm;
			Point.CombCm = FMath::Lerp(Point.OldRestCm, Point.RestCm, Alpha);
		}
	}
}

void FMurimHeroHair::FindRest(const FMurimHeroRig& Rig, const TArray<FTransform>& Local, TArray<FTransform>& Component)
{
	for (FChain& Chain : Chains)
	{
		for (int32 Index = 0; Index < Chain.Bones.Num(); ++Index)
		{
			const int32 Bone = Chain.Bones[Index];
			const int32 Parent = Rig.Parents[Bone];
			Component[Bone] = Parent == INDEX_NONE ? Local[Bone] : Local[Bone] * Component[Parent];
			Chain.Points[Index].RestCm = Component[Bone].GetLocation();
		}
		FPoint& Tip = Chain.Points.Last();
		Tip.RestCm = Component[Chain.Bones.Last()].TransformPosition(Chain.TipLocal);
		if (Chest != INDEX_NONE)
		{
			LieOnBack(Chain, Component[Chest], Component[Waist]);
		}
	}
}

void FMurimHeroHair::LieOnBack(FChain& Chain, const FTransform& ChestNow, const FTransform& WaistNow) const
{
	// Leaning forward with her head up brings the head nearer to the back, and the hair is as long as before. So it is
	// not tied to places on the back: it runs on as it is combed there, and every link takes up a share of what the
	// one above is off to the side. Taking up all of it at once would put a corner in the lock that runs down it.
	const auto OnBack = [&](const FPoint& Point)
	{
		return FMath::Lerp(WaistNow.TransformPosition(Point.OnWaist), ChestNow.TransformPosition(Point.OnChest),
		                   Point.ChestShare);
	};
	FVector Above = Chain.Points[0].RestCm;
	FVector HeadAbove = Above;
	FVector BackAbove = OnBack(Chain.Points[0]);
	for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
	{
		FPoint& Point = Chain.Points[Index];
		const FVector Back = OnBack(Point);
		if (Point.LengthCm <= 0.0) // While she is combed
		{
			Point.RestCm = FMath::Lerp(Point.RestCm, Back, Point.BackShare);
			continue;
		}
		const FVector ByHead = (Point.RestCm - HeadAbove).GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		const FVector Down = (Back - BackAbove).GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		const FVector Aside = FVector::VectorPlaneProject(BackAbove - Above, Down) * (GTakenUp / Point.LengthCm);
		const FVector ByBack = Down + Aside / FMath::Sqrt(1.0 + Aside.SizeSquared() / FMath::Square(GMostSlant));
		const FVector Way = FMath::Lerp(ByHead, ByBack.GetSafeNormal(), Point.BackShare)
		                        .GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		HeadAbove = Point.RestCm;
		BackAbove = Back;
		Point.RestCm = Above + Way * Point.LengthCm;
		Above = Point.RestCm;
	}
}

/** A pose may begin with an elbow where the comb has a lock. Let the hair find its place now, not in the next frames.
 */
void FMurimHeroHair::SetDown(const FVector& Pull)
{
	// Nothing of the run or the turn before may blow on it while it settles.
	Owed = 0.0;
	Turning = 0.0;
	TurnSpeed = 0.0;
	Spin = 0.0;
	HeadRise = 0.0;
	Wave[0] = Wave[1] = Wave[2] = FVector::ZeroVector;
	AirPull = FVector::ZeroVector;
	LastSpeed = FVector::ZeroVector;
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			Point.OffCm = Point.Speed = FVector::ZeroVector;
		}
	}
	TakeOver(1.0);
	Place(1.0);
	for (int32 Index = 0; Index < GSetDownSteps; ++Index)
	{
		Place(1.0);
		Substep(Pull, 0.0, 0.0);
	}
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			Point.Speed = FVector::ZeroVector;
			Point.EarlierOffCm = Point.OffCm;
			Point.ShownCm = Point.RestCm + Point.OffCm;
		}
	}
	bSettled = true;
}

void FMurimHeroHair::FindLoads(const FVector& Pull)
{
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			// It hangs from its root, so the ends feel the most.
			const FVector Sag = FMath::Lerp(HeadSag, BackSag, Point.BackShare);
			// By its own distance from the root. A short link that may go as far as the ends would flip over.
			const double Stretch =
			    Point.OffCm.SizeSquared() / FMath::Square(FMath::Clamp(Point.ReachCm, 1.0, GSpringyCm));
			const FVector Waved = Point.Depth < 0.5 ? FMath::Lerp(Wave[0], Wave[1], 2.0 * Point.Depth)
			                                        : FMath::Lerp(Wave[1], Wave[2], 2.0 * Point.Depth - 1.0);
			// Outward from where it hangs just now, so the ends still come round last.
			const double Reach = FVector::Dist2D(Point.CombCm, Shoulders.HeadCm);
			const FVector Fling = (Point.CombCm + Point.OffCm - Shoulders.HeadCm).GetSafeNormal2D() *
			                      FMath::Min(Reach * Spin * Spin * GFlingShare, GMostFling);
			const FVector Lively =
			    (Fling + Waved * (1.0 - MurimHeroMath::Ease(Turning))) * (Chain.bBehind ? 1.0 : GFaceShare);
			Point.Load = (Pull + Sag + Lively) * Point.Depth - Point.OffCm * (GStiffness * Stretch);
		}
	}
	for (const FLink& Link : Links)
	{
		FPoint& A = Chains[Link.ChainA].Points[Link.Point];
		FPoint& B = Chains[Link.ChainB].Points[Link.Point];
		const FVector Toward = (B.OffCm - A.OffCm) * GSideStiffness + (B.Speed - A.Speed) * GSideDampingPerSec;
		A.Load += Toward;
		B.Load -= Toward;
	}
}

FVector FMurimHeroHair::FindSway() const
{
	const FVector Along = AirPull.GetSafeNormal2D();
	const FVector Back = -Shoulders.Ahead.GetSafeNormal2D();
	const double Behind = FVector::DotProduct(Back, Along); // Hair in front of her, as in a reversal, does not sway
	// Carry the quicker jog's smaller shoulder swing down to the tips.
	// Once the hair streams out, more speed should not widen every wave.
	const double Sway = FMath::Min(AirPull.Size2D() * GSwayShare, GMaxSwayCmPerSec2);
	return (Back - Along * Behind) * (Sway * FMath::Max(0.0, Behind) * (1.0 - MurimHeroMath::Ease(Turning)));
}

void FMurimHeroHair::RunDown()
{
	const double Rise = (Shoulders.HeadCm.Z - LastShoulders.HeadCm.Z) / StepSec;
	HeadRise += (Rise - HeadRise) * FMath::Min(1.0, StepSec / GPulseSec);
	const double Streams = FMath::Min(1.0, AirPull.Size2D() / GMostSwayPull); // Standing she may nod and it hangs still
	const double Bounce = (HeadRise - Rise) / GPulseSec * GPulseShare * Streams;
	Wave[0] = FindSway() + FVector::UpVector * Bounce;
	const double Share = FMath::Min(1.0, StepSec / GWaveSec);
	Wave[1] += (Wave[0] - Wave[1]) * Share;
	Wave[2] += (Wave[1] - Wave[2]) * Share;
}

void FMurimHeroHair::Swing(FChain& Chain) const
{
	const int32 Count = Chain.Points.Num();
	for (int32 Index = 1; Index < Count; ++Index)
	{
		// The pull home and the stiffness of the lock as they are now. What they become in the step is in Give.
		FPoint& Point = Chain.Points[Index];
		FVector Bent = FVector::ZeroVector;
		const auto Off = [&Chain](int32 At) { return Chain.Points[At].OffCm; };
		const auto Corner = [&Off](int32 At) { return Off(At - 1) - 2.0 * Off(At) + Off(At + 1); };
		Bent += Index >= 2 ? Corner(Index - 1) : FVector::ZeroVector;
		Bent -= Index + 1 < Count ? 2.0 * Corner(Index) : FVector::ZeroVector;
		Bent += Index + 2 < Count ? Corner(Index + 1) : FVector::ZeroVector;
		Point.Load = Point.Speed + (Point.Load - GStiffness * Point.OffCm - GBendStiffness * Bent) * StepSec;
	}
	for (int32 Index = 1; Index < Count; ++Index)
	{
		FPoint& Point = Chain.Points[Index];
		Point.Speed = FVector::ZeroVector;
		for (int32 Other = 1; Other < Count; ++Other)
		{
			Point.Speed += Chain.Points[Other].Load * Chain.GiveOf(Index, Other);
		}
	}
}

void FMurimHeroHair::AddTouch(const FChain& Chain, int32 Index, int32 Slot, bool bLink,
                              TStaticArray<FTouch, MaxTouches>& Touches, int32& InOutCount) const
{
	const FCapsule& Capsule = Capsules[Slot];
	const FPoint& Point = Chain.Points[Index];
	const FPoint& Above = Chain.Points[Index - 1];
	const FVector Off = bLink ? 0.5 * (Point.OffCm + Above.OffCm) : Point.OffCm;
	const FVector Now = (bLink ? 0.5 * (Point.CombCm + Above.CombCm) : Point.CombCm) + Off;
	const FVector Out = Now - NearestOnSegment(Now, Capsule.A, Capsule.B);
	const double Room = bLink ? Point.LinkRoom[Slot] : Point.Room[Slot];
	if (Out.SizeSquared() >= FMath::Square(Room + GNearCm) || InOutCount >= MaxTouches)
	{
		return; // As good as always, and this runs some thousand times a frame
	}
	const FVector Before = (bLink ? 0.5 * (Point.LastCombCm + Above.LastCombCm) : Point.LastCombCm) + Off;
	const double Far = Out.Size();
	const double Left = FVector::Dist(Before, NearestOnSegment(Before, Capsule.LastA, Capsule.LastB)) - Room;
	FTouch& Touch = Touches[InOutCount++];
	Touch.Out = Out.GetSafeNormal(UE_SMALL_NUMBER, Chain.bBehind ? -Shoulders.Ahead : Shoulders.Ahead);
	Touch.LeastSpeed =
	    FMath::Min(GMostPushCmPerSec, (Left * (1.0 - GApproachPerSec * StepSec) - (Far - Room)) / StepSec);
	Touch.Point = Index;
	Touch.bLink = bLink;
	Touch.Yields = !bLink ? Chain.GiveOf(Index, Index)
	                      : 0.25 * (Chain.GiveOf(Index, Index) + 2.0 * Chain.GiveOf(Index, Index - 1) +
	                                Chain.GiveOf(Index - 1, Index - 1));
	Touch.Push = 0.0;
}

void FMurimHeroHair::AddFront(const FChain& Chain, int32 Index, TStaticArray<FTouch, MaxTouches>& Touches,
                              int32& InOutCount) const
{
	const double Left = GFreeAheadCm - FVector::DotProduct(Chain.Points[Index].OffCm, Shoulders.Ahead);
	if (Left < GNearCm && InOutCount < MaxTouches)
	{
		FTouch& Touch = Touches[InOutCount++];
		Touch.Out = -Shoulders.Ahead;
		Touch.LeastSpeed = FMath::Min(GMostPushCmPerSec, -Left * GApproachPerSec);
		Touch.Point = Index;
		Touch.bLink = false;
		Touch.Yields = Chain.GiveOf(Index, Index);
		Touch.Push = 0.0;
	}
}

void FMurimHeroHair::KeepClear(FChain& Chain) const
{
	TStaticArray<FTouch, MaxTouches> Touches;
	int32 Count = 0;
	for (int32 Index = Chain.Points.Num() - 1; Index > 0; --Index)
	{
		for (int32 Slot = 0; Slot < Capsules.Num(); ++Slot)
		{
			AddTouch(Chain, Index, Slot, false, Touches, Count);
			if (Capsules[Slot].bArm)
			{
				AddTouch(Chain, Index, Slot, true, Touches, Count);
			}
		}
		if (Chain.bBehind)
		{
			AddFront(Chain, Index, Touches, Count);
		}
	}
	const auto Leaves = [&Chain](int32 At) { return Chain.Points[At].Speed - Chain.Points[At].Behind; };
	for (int32 Round = 0; Round < GTouchRounds; ++Round)
	{
		for (int32 Index = 0; Index < Count; ++Index)
		{
			FTouch& Touch = Touches[Index];
			const FVector Speed =
			    Touch.bLink ? 0.5 * (Leaves(Touch.Point) + Leaves(Touch.Point - 1)) : Leaves(Touch.Point);
			const double Short = Touch.LeastSpeed - FVector::DotProduct(Speed, Touch.Out) - GTouchSoftness * Touch.Push;
			const double Push = FMath::Max(0.0, Touch.Push + Short / (Touch.Yields + GTouchSoftness));
			const double More = Push - Touch.Push;
			if (More == 0.0)
			{
				continue;
			}
			Touch.Push = Push;
			for (int32 At = 1; At < Chain.Points.Num(); ++At)
			{
				const double Give = Touch.bLink
				                        ? 0.5 * (Chain.GiveOf(At, Touch.Point) + Chain.GiveOf(At, Touch.Point - 1))
				                        : Chain.GiveOf(At, Touch.Point);
				Chain.Points[At].Speed += Touch.Out * (More * Give);
			}
		}
	}
}

/** Goes the step, and then only the length is put right, from the root to the tip. */
void FMurimHeroHair::Move(FChain& Chain)
{
	for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
	{
		FPoint& Point = Chain.Points[Index];
		const FPoint& Above = Chain.Points[Index - 1];
		const FVector AboveCm = Above.CombCm + Above.OffCm;
		const FVector Wanted = Point.CombCm + Point.OffCm + (Point.Speed - Point.Behind) * StepSec;
		const FVector Combed = (Point.CombCm - Above.CombCm).GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		const FVector Way = (Wanted - AboveCm).GetSafeNormal(UE_SMALL_NUMBER, Combed);
		Point.EarlierOffCm = Point.OffCm;
		Point.OffCm = AboveCm + Way * Point.LengthCm - Point.CombCm;
		Point.Speed = (Point.OffCm - Point.EarlierOffCm) / StepSec + Point.Behind;
	}
}

void FMurimHeroHair::Substep(const FVector& Pull, double TurnedRad, double TurnRate)
{
	// A turn to another heading leaves the ends behind the most, chest first. The twist of a stride hardly does.
	const double Twisted = FMath::Asin(FMath::Clamp(
	    FVector::CrossProduct(LastShoulders.Ahead.GetSafeNormal2D(), Shoulders.Ahead.GetSafeNormal2D()).Z, -1.0, 1.0));
	const double Rate = FMath::Min(1.0, FMath::RadiansToDegrees(TurnRate) / GTurningDegPerSec);
	Turning += (Rate - Turning) * FMath::Min(1.0, StepSec / GTurnFadeSec);
	const double Share = GMoveShare + (GTurnShare - GMoveShare) * MurimHeroMath::Ease(Turning);
	const double RateRad = (TurnedRad * Share + Twisted * (Share - GMoveShare)) / StepSec;
	// Shoulder twist adds to the turn on the first frame of a cut. Spread that
	// impulse over a few fixed steps so the ends follow without flicking.
	constexpr double LagSec = 0.0375;
	TurnSpeed += (RateRad - TurnSpeed) * (1.0 - FMath::Exp(-StepSec / LagSec));
	const FVector About = FVector::UpVector * TurnSpeed;
	Spin += (TurnRate * MurimHeroMath::Ease(Turning) - Spin) * FMath::Min(1.0, StepSec / GFlingFadeSec);
	RunDown();
	const double Forward = FMath::Max(0.0, FVector::DotProduct(AirPull, Shoulders.Ahead));
	FindLoads(Pull - Shoulders.Ahead * (Forward * (1.0 - GHeadwindShare)));
	for (FChain& Chain : Chains)
	{
		for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
		{
			FPoint& Point = Chain.Points[Index];
			Point.Behind = ((Point.CombCm - Point.LastCombCm) * (GMoveShare / StepSec) +
			                FVector::CrossProduct(About, Point.CombCm - Shoulders.HeadCm)) *
			               Point.Depth;
			const double Trails = -FVector::DotProduct(Point.OffCm, Point.Behind.GetSafeNormal()) / GMostTrailCm;
			Point.Behind *= 1.0 - MurimHeroMath::Ease(Trails);
		}
		Swing(Chain);
		KeepClear(Chain);
		Move(Chain);
	}
}

void FMurimHeroHair::FindSag(const FMurimHeroRig& Rig, const TArray<FTransform>& Component)
{
	// The combed shape already hangs under gravity. Only the lean of what carries it changes that.
	const auto Sag = [&](int32 Bone)
	{
		const FQuat Lean = Component[Bone].GetRotation() * Rig.RefComponent[Bone].GetRotation().Inverse();
		return (Lean.RotateVector(FVector::UpVector) - FVector::UpVector) * GHairGravityCmPerSec2;
	};
	HeadSag = Rig.Head != INDEX_NONE ? Sag(Rig.Head) : FVector::ZeroVector;
	BackSag = Chest != INDEX_NONE ? Sag(Chest) : HeadSag;
	if (Chest != INDEX_NONE)
	{
		// Leaning forward lays the hair down on her back, and the back carries it. Only away from it is a free fall.
		const double Into = FVector::DotProduct(BackSag, NewShoulders.Ahead);
		BackSag -= NewShoulders.Ahead * (FMath::Max(0.0, Into) * GCarriedShare);
	}
}

FVector FMurimHeroHair::FindPull(const FMurimHeroHairInput& Input)
{
	const FVector Speed = (Input.ComponentToWorld.GetLocation() - LastToWorld.GetLocation()) / SinceSec;
	FVector Pull = (LastSpeed - Speed) / SinceSec * GBodyShare;
	Pull.Z = FMath::Clamp(Pull.Z, -200.0, 200.0); // A step up is not a leap
	Pull = Pull.GetClampedToMaxSize(GMaxBodyPull);
	LastSpeed = Speed;
	const FVector Air = FVector(Speed.X, Speed.Y, Speed.Z * 0.5) * -GAirPerSec;
	AirPull = Input.ComponentToWorld.GetRotation().UnrotateVector(Air);
	Pull += Input.WindCmPerSec2 + Air;
	return Input.ComponentToWorld.GetRotation().UnrotateVector(Pull).GetClampedToMaxSize(GMaxPull);
}

void FMurimHeroHair::Turn(const FMurimHeroRig& Rig, const FChain& Chain, const TArray<FTransform>& Local,
                          TArray<FTransform>& Component) const
{
	for (int32 Index = 0; Index < Chain.Bones.Num(); ++Index)
	{
		const int32 Bone = Chain.Bones[Index];
		const int32 Parent = Rig.Parents[Bone];
		FTransform& Joint = Component[Bone];
		Joint = Parent == INDEX_NONE ? Local[Bone] : Local[Bone] * Component[Parent];
		const bool bLast = Index + 1 == Chain.Bones.Num();
		const FVector Reach = bLast ? Chain.TipLocal : Local[Chain.Bones[Index + 1]].GetLocation();
		const FVector Combed = Joint.TransformVector(Reach).GetSafeNormal();
		const FVector Wanted = (Chain.Points[Index + 1].ShownCm - Chain.Points[Index].ShownCm).GetSafeNormal();
		if (!Combed.IsNearlyZero() && !Wanted.IsNearlyZero())
		{
			Joint.SetRotation((FQuat::FindBetweenNormals(Combed, Wanted) * Joint.GetRotation()).GetNormalized());
		}
	}
}

void FMurimHeroHair::Step(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input, const TArray<FTransform>& Local,
                          TArray<FTransform>& InOutComponent)
{
	if (Chains.IsEmpty())
	{
		return;
	}
	MoveCapsules(InOutComponent);
	NewShoulders = Chest != INDEX_NONE ? FindShoulders(Rig, InOutComponent) : NewShoulders;
	FindRest(Rig, Local, InOutComponent);
	FindSag(Rig, InOutComponent);
	if (Input.Dt <= 0.0 || !bSettled)
	{
		SetDown(Input.ComponentToWorld.GetRotation().UnrotateVector(Input.WindCmPerSec2));
		LastToWorld = Input.ComponentToWorld;
		SinceSec = 0.0;
	}
	else
	{
		Owed += Input.Dt;
		SinceSec += Input.Dt;
		if (Owed >= StepSec * (1.0 - 1.0e-4)) // Until then the body's movement waits for the step that will use it
		{
			CatchUp(Input);
		}
		// Shown one step behind, so that time left over between frames can be blended in. Only the sway is late. The
		// hair itself is where the body is now.
		const double Alpha = FMath::Clamp(Owed / StepSec, 0.0, 1.0);
		for (FChain& Chain : Chains)
		{
			for (FPoint& Point : Chain.Points)
			{
				Point.ShownCm = Point.RestCm + FMath::Lerp(Point.EarlierOffCm, Point.OffCm, Alpha);
			}
		}
	}
	for (const FChain& Chain : Chains)
	{
		Turn(Rig, Chain, Local, InOutComponent);
	}
}

void FMurimHeroHair::CatchUp(const FMurimHeroHairInput& Input)
{
	const FVector Pull = FindPull(Input);
	const FVector LastAir = AirPull;
	const double Turned = FRotator::NormalizeAxis(Input.ComponentToWorld.Rotator().Yaw - LastToWorld.Rotator().Yaw);
	const double TurnRate = FMath::DegreesToRadians(FMath::Abs(Turned)) / SinceSec;
	LastToWorld = Input.ComponentToWorld;
	SinceSec = 0.0;
	const int32 Due = FMath::Max(1, FMath::FloorToInt32(Owed / StepSec + 1.0e-4));
	const int32 Steps = FMath::Min(Due, GMaxSubsteps);
	// The old body is as old as the time that is owed, and the steps cover only their own part of it.
	const double Covered = Due > Steps ? 1.0 : FMath::Min(1.0, Steps * StepSec / Owed);
	Owed = FMath::Max(0.0, Owed - Due * StepSec);
	const double TurnedRad = FMath::DegreesToRadians(FMath::Clamp(Turned, -45.0, 45.0)) / Steps;
	for (int32 Index = 0; Index < Steps; ++Index)
	{
		Place(Covered * (Index + 1) / Steps);
		// The pull is known in the frame she ends up in. While she is still coming round it has another side of her.
		const FQuat StillToTurn(FVector::UpVector, TurnedRad * (Steps - Covered * (Index + 0.5)));
		AirPull = StillToTurn.RotateVector(LastAir);
		Substep(StillToTurn.RotateVector(Pull), TurnedRad, TurnRate);
	}
	TakeOver(Covered);
}

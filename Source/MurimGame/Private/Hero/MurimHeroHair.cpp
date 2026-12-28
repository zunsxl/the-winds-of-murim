#include "Hero/MurimHeroHair.h"

namespace
{
constexpr double GHairGravityCmPerSec2 = 980.0;
constexpr double GSagShare = 1.0;
constexpr double GCarriedShare = 0.9; // Of the weight of hair that lies on her back
constexpr double GAirPerSec = 0.25;   // Drag, per unit of speed through the air
constexpr double GBodyShare = 0.12;   // How much of the body's own change of speed the hair feels
constexpr double GMaxBodyPull = 180.0;
constexpr double GMaxPull = 520.0;
constexpr double GTurnShare = 0.18;      // How much of a turn the hair is left behind by
constexpr double GRootStiffness = 120.0; // Per second squared, toward the combed shape
constexpr double GTipStiffness = 80.0;
constexpr double GDampingPerSec = 12.5;     // Close to critical, so it follows and settles without swinging through
constexpr double GRideShare = 0.86;         // How much of the head's own movement the strands ride along with
constexpr double GMaxSpeedCmPerSec = 230.0; // Against the head
constexpr double GGiveWayCmPerSec = 370.0;  // More, where her body pushes it
constexpr double GFastestCmPerSec = 185.0;  // Whatever drives it, beside what it rides along with
constexpr double GSideBySideCm = 13.0;      // Strands combed closer than this belong to one mass
constexpr double GClosestShare = 0.70;      // How far that mass may bunch or spread
constexpr double GWidestShare = 1.12;
constexpr double GRootBendDeg = 22.0;
constexpr double GTipBendDeg = 15.0;
constexpr double GFaceLockRoomCm = 3.0;    // Clear the core of the 4.5 cm shoulder without a full second collision pass
constexpr double GFaceLockResponse = 0.92; // Soften the first free sample after a shoulder releases the tip
constexpr double GMostFoldDeg = 24.0;   // Of one joint beyond its comb. Sharper, and the locks show hooks
constexpr double GMiddleFoldDeg = 22.4; // Half-way down a face lock, where a hard stop folds it the most
constexpr int32 GMiddleJoint = 3;
constexpr double GLeastDown = 0.35;                              // Of a link of the target, along her back
constexpr double GPushedFoldRad = FMath::DegreesToRadians(20.0); // More where her body pushes it
constexpr int32 GRelaxRounds = 8;
constexpr double GMostSlant = 0.6;      // How steeply it may run toward the back or away from it, as a sine
constexpr double GMostBackShare = 0.92; // Of the combed shape. The little left lets a nod reach the tips
constexpr double GNeckOverCm = 13.0;    // Height over which the hair passes from the head to the back
constexpr double GChestToCm = 8.0;      // Below the shoulders the chest carries it this far, then the waist takes over
constexpr double GWaistOverCm = 16.0;
constexpr double GBehindCm = 3.0;
constexpr double GFreeAheadCm = 1.0; // A lock of the back may move forward this far, and then ever harder
constexpr double GSoftAheadCm = 3.0;
constexpr double GFreeTrailCm = 4.0; // And this far off her back
constexpr double GSoftTrailCm = 4.0;
constexpr double GFreeAsideCm = 1.5; // The same to either side, for every lock
constexpr double GSoftAsideCm = 2.5;
constexpr int32 GPasses = 4;
constexpr int32 GSetDownRounds = 6;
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

FVector NearestOnCapsule(const FVector& Point, const FVector& A, const FVector& Delta, double InvLengthSq)
{
	const double Alpha =
	    InvLengthSq == 0.0 ? 0.0 : FMath::Clamp(FVector::DotProduct(Point - A, Delta) * InvLengthSq, 0.0, 1.0);
	return A + Delta * Alpha;
}

/**
 * From a point this far off the core of a capsule to its surface. Hair of the back leaves her to the rear, also where
 * the way through her throat would be shorter. The locks beside her face leave her to the front in the same way, or
 * they would flip over her shoulder and back.
 */
FVector WayOut(const FVector& Off, double Room, bool bOneSide, const FVector& NotToward)
{
	const double Far = Off.Size();
	if (Far >= Room || (!bOneSide && Far < 1.0e-3))
	{
		return FVector::ZeroVector;
	}
	const double Wrong = bOneSide ? FMath::Max(0.0, FVector::DotProduct(Off, NotToward)) : 0.0;
	const FVector Out = (Off - NotToward * Wrong).GetSafeNormal(UE_SMALL_NUMBER, -NotToward);
	const double Along = FVector::DotProduct(Off, Out);
	return Out * (FMath::Sqrt(FMath::Max(0.0, Room * Room - Far * Far + Along * Along)) - Along);
}

/** A link that goes on from another turns by no more than this. It keeps its length. */
FVector Unfold(const FVector& First, const FVector& Above, const FVector& At, double MostRad)
{
	const FVector Onward = (Above - First).GetSafeNormal();
	const FVector Now = (At - Above).GetSafeNormal(UE_SMALL_NUMBER, Onward);
	const double Whole = FMath::Acos(FMath::Clamp(FVector::DotProduct(Onward, Now), -1.0, 1.0));
	if (Whole <= MostRad)
	{
		return At;
	}
	const FQuat Part = FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(Onward, Now), MostRad / Whole);
	return Above + Part.RotateVector(Onward) * FVector::Dist(At, Above);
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
	MoveCapsules(Rig.RefComponent);
	PlaceCapsules(1.0);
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
			Links.Add(FLink{A, B, Point, Apart});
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

/** How far each joint may bend, as an angle and as the way off the straight line between its neighbours. */
void FMurimHeroHair::FindBends(FChain& Chain)
{
	for (int32 Index = 1; Index + 1 < Chain.Points.Num(); ++Index)
	{
		const FVector Upper = Chain.Points[Index].RestCm - Chain.Points[Index - 1].RestCm;
		const FVector Lower = Chain.Points[Index + 1].RestCm - Chain.Points[Index].RestCm;
		const double Combed = FMath::Acos(FVector::DotProduct(Upper.GetSafeNormal(), Lower.GetSafeNormal()));
		const double Most = Combed + FMath::DegreesToRadians(GMostFoldDeg);
		const bool bMiddle = !Chain.bBehind && Index == GMiddleJoint;
		Chain.Points[Index].MostBendRad = bMiddle ? Combed + FMath::DegreesToRadians(GMiddleFoldDeg) : Most;
		const double Across = FMath::Sqrt(Upper.SizeSquared() + Lower.SizeSquared() +
		                                  2.0 * Upper.Size() * Lower.Size() * FMath::Cos(Most));
		Chain.Points[Index].MostOffCm = Upper.Size() * Lower.Size() * FMath::Sin(Most) / Across;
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
		FindBends(Chain);

		for (int32 Index = 0; Index < Chain.Points.Num(); ++Index)
		{
			FPoint& Point = Chain.Points[Index];
			Point.Depth = static_cast<double>(Index) / (Chain.Points.Num() - 1);
			Point.BendLimitRad = FMath::DegreesToRadians(FMath::Lerp(GRootBendDeg, GTipBendDeg, Point.Depth));
			Point.CosBendLimit = FMath::Cos(Point.BendLimitRad);
			Point.LengthCm = Index == 0 ? 0.0 : FVector::Dist(Point.RestCm, Chain.Points[Index - 1].RestCm);
			for (int32 Slot = 0; Slot < Capsules.Num(); ++Slot)
			{
				// Hair combed closer than a capsule's surface keeps its own distance and is not pushed off it.
				const FVector Core = NearestOnSegment(Point.RestCm, Capsules[Slot].A, Capsules[Slot].B);
				Point.Room[Slot] = FMath::Min(Capsules[Slot].RadiusCm, FVector::Dist(Point.RestCm, Core));
				Point.RoomSq[Slot] = FMath::Square(Point.Room[Slot]);
				if (Index > 0)
				{
					const FVector Middle = 0.5 * (Point.RestCm + Chain.Points[Index - 1].RestCm);
					const FVector LinkCore = NearestOnSegment(Middle, Capsules[Slot].A, Capsules[Slot].B);
					Point.LinkRoom[Slot] = FMath::Min(Capsules[Slot].RadiusCm, FVector::Dist(Middle, LinkCore));
					Point.LinkRoomSq[Slot] = FMath::Square(Point.LinkRoom[Slot]);
				}
			}
		}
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
	NewShoulders = OldShoulders = Shoulders = FindShoulders(Rig, Rig.RefComponent);
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			const double Below = NewShoulders.AtCm.Z - Point.RestCm.Z;
			Point.OnChest = Rig.RefComponent[Chest].InverseTransformPosition(Point.RestCm);
			Point.OnWaist = Rig.RefComponent[Waist].InverseTransformPosition(Point.RestCm);
			Point.DownChest = Rig.RefComponent[Chest].InverseTransformVector(FVector::DownVector);
			Point.DownWaist = Rig.RefComponent[Waist].InverseTransformVector(FVector::DownVector);
			Point.ChestShare = 1.0 - MurimHeroMath::Ease((Below - GChestToCm) / GWaistOverCm);
			Point.BackShare = GMostBackShare * MurimHeroMath::Ease((Below + GNeckOverCm) / (GNeckOverCm + 6.0));
			Point.MostAhead = FVector::DotProduct(Point.RestCm - NewShoulders.AtCm, NewShoulders.Ahead);
		}
		Chain.bBehind = Chain.Points.Last().MostAhead < -GBehindCm;
	}
}

FMurimHeroHair::FShoulderLine FMurimHeroHair::FindShoulders(const FMurimHeroRig& Rig,
                                                            const TArray<FTransform>& Component) const
{
	const FQuat Turned = Component[Chest].GetRotation() * Rig.RefComponent[Chest].GetRotation().Inverse();
	FShoulderLine Line;
	Line.AtCm = 0.5 * (Component[Rig.UpperArms[0]].GetLocation() + Component[Rig.UpperArms[1]].GetLocation());
	Line.Ahead = Turned.RotateVector(MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetForwardVector());
	Line.Right = FVector::CrossProduct(FVector::UpVector, Line.Ahead).GetSafeNormal();
	return Line;
}

void FMurimHeroHair::MoveCapsules(const TArray<FTransform>& Component)
{
	for (FCapsule& Capsule : Capsules)
	{
		Capsule.NewA = Component[Capsule.Bone].TransformPosition(Capsule.FromOffset);
		Capsule.NewB = Component[Capsule.Bone].TransformPosition(Capsule.ToOffset);
		Capsule.NewDelta = Capsule.NewB - Capsule.NewA;
		const double LengthSq = Capsule.NewDelta.SizeSquared();
		Capsule.NewInvLengthSq = LengthSq < UE_DOUBLE_SMALL_NUMBER ? 0.0 : 1.0 / LengthSq;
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
	OldShoulders.AtCm = FMath::Lerp(OldShoulders.AtCm, NewShoulders.AtCm, Share);
	OldShoulders.Ahead = FMath::Lerp(OldShoulders.Ahead, NewShoulders.Ahead, Share).GetSafeNormal();
	OldShoulders.Right = FVector::CrossProduct(FVector::UpVector, OldShoulders.Ahead).GetSafeNormal();
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			Point.OldRestCm = FMath::Lerp(Point.OldRestCm, Point.RestCm, Share);
		}
	}
}

void FMurimHeroHair::PlaceCapsules(double Alpha)
{
	for (FCapsule& Capsule : Capsules)
	{
		Capsule.A = FMath::Lerp(Capsule.OldA, Capsule.NewA, Alpha);
		Capsule.B = FMath::Lerp(Capsule.OldB, Capsule.NewB, Alpha);
		Capsule.Delta = Capsule.B - Capsule.A;
		const double LengthSq = Capsule.Delta.SizeSquared();
		Capsule.InvLengthSq = LengthSq < UE_DOUBLE_SMALL_NUMBER ? 0.0 : 1.0 / LengthSq;
	}
	Shoulders.AtCm = FMath::Lerp(OldShoulders.AtCm, NewShoulders.AtCm, Alpha);
	Shoulders.Ahead = FMath::Lerp(OldShoulders.Ahead, NewShoulders.Ahead, Alpha).GetSafeNormal();
	Shoulders.Right = FVector::CrossProduct(FVector::UpVector, Shoulders.Ahead).GetSafeNormal();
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
			if (Tip.LengthCm > 0.0)
			{
				Relax(Chain, Component[Chest].TransformVector(Tip.DownChest));
			}
		}
	}
}

void FMurimHeroHair::LieOnBack(FChain& Chain, const FTransform& ChestNow, const FTransform& WaistNow) const
{
	// Leaning forward with her head up brings the head nearer to the back, and the hair is as long as before. So it is
	// not tied to places on the back: it keeps its distance from it and slides along it, down as far as it reaches.
	FVector Above = Chain.Points[0].RestCm;
	FVector HeadAbove = Above;
	for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
	{
		FPoint& Point = Chain.Points[Index];
		const FVector ByHead = (Point.RestCm - HeadAbove).GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		HeadAbove = Point.RestCm;
		const FVector Back = FMath::Lerp(WaistNow.TransformPosition(Point.OnWaist),
		                                 ChestNow.TransformPosition(Point.OnChest), Point.ChestShare);
		if (Point.LengthCm <= 0.0) // While she is combed
		{
			Point.RestCm = FMath::Lerp(Point.RestCm, Back, Point.BackShare);
			continue;
		}
		const FVector Down = FMath::Lerp(WaistNow.TransformVector(Point.DownWaist),
		                                 ChestNow.TransformVector(Point.DownChest), Point.ChestShare)
		                         .GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		const FVector Off = Back - Above;
		const FVector Toward =
		    (Off - Down * FVector::DotProduct(Off, Down)).GetClampedToMaxSize(Point.LengthCm * GMostSlant);
		const FVector ByBack = Toward + Down * FMath::Sqrt(FMath::Square(Point.LengthCm) - Toward.SizeSquared());
		const FVector Way = FMath::Lerp(ByHead, ByBack / Point.LengthCm, Point.BackShare)
		                        .GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		Point.RestCm = Above + Way * Point.LengthCm;
		Above = Point.RestCm;
	}
}

void FMurimHeroHair::SetDown()
{
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			Point.AtCm = Point.LastCm = Point.ShownCm = Point.OldRestCm = Point.RestCm;
		}
	}
	TakeOver(1.0);
	// A pose may begin with an elbow where the comb has a lock. Clear that now, not over the next frames.
	PlaceCapsules(1.0);
	for (int32 Round = 0; Round < GSetDownRounds; ++Round)
	{
		Settle(1.0);
	}
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			Point.LastCm = Point.ShownCm = Point.AtCm;
			Point.OffCm = Point.EarlierOffCm = Point.AtCm - Point.RestCm;
		}
	}
	Owed = 0.0;
	LastSpeed = FVector::ZeroVector;
	bSettled = true;
}

void FMurimHeroHair::Relax(FChain& Chain, const FVector& DownBack) const
{
	for (int32 Round = 0; Round < GRelaxRounds; ++Round)
	{
		for (int32 Index = 1; Index + 1 < Chain.Points.Num(); ++Index)
		{
			FPoint& Corner = Chain.Points[Index];
			FVector& Above = Chain.Points[Index - 1].RestCm;
			FVector& Below = Chain.Points[Index + 1].RestCm;
			const FVector Off = Corner.RestCm - NearestOnSegment(Corner.RestCm, Above, Below);
			const double Far = Off.Size();
			if (Far > Corner.MostOffCm)
			{
				const FVector Excess = Off * (0.5 * (Far - Corner.MostOffCm) / Far);
				Corner.RestCm -= Excess;
				Below += Excess;
				Above += Index > 1 ? Excess : FVector::ZeroVector; // The root stays on her head
			}
		}
		for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
		{
			FPoint& Point = Chain.Points[Index];
			for (int32 Slot = 0; Slot < Capsules.Num(); ++Slot)
			{
				const FCapsule& Capsule = Capsules[Slot];
				if (Capsule.bArm)
				{
					continue;
				}
				const FVector Core =
				    NearestOnCapsule(Point.RestCm, Capsule.NewA, Capsule.NewDelta, Capsule.NewInvLengthSq);
				const FVector Off = Point.RestCm - Core;
				if (Off.SizeSquared() < Point.RoomSq[Slot])
				{
					Point.RestCm += WayOut(Off, Point.Room[Slot], Chain.bBehind, NewShoulders.Ahead);
				}
			}
			const FVector& Above = Chain.Points[Index - 1].RestCm;
			FVector Way = (Point.RestCm - Above).GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
			if (Chain.bBehind)
			{
				// Squeezed between her neck and her shoulders it may bend, but it always runs on down her back.
				const double Short = GLeastDown - FVector::DotProduct(Way, DownBack);
				Way = (Way + DownBack * FMath::Max(0.0, Short)).GetSafeNormal(UE_SMALL_NUMBER, DownBack);
			}
			Point.RestCm = Above + Way * Point.LengthCm;
		}
	}
}

void FMurimHeroHair::PushOut(FPoint& Point, bool bBehind) const
{
	// There and back again, so a strand squeezed between two parts of her finds the way out of both.
	const int32 Count = Capsules.Num();
	const FVector NotToward = bBehind ? Shoulders.Ahead : -Shoulders.Ahead;
	for (int32 Turn = 0; Turn < Count * 2; ++Turn)
	{
		const int32 Slot = Turn < Count ? Turn : Count * 2 - 1 - Turn;
		const FCapsule& Capsule = Capsules[Slot];
		const FVector Off = Point.AtCm - NearestOnCapsule(Point.AtCm, Capsule.A, Capsule.Delta, Capsule.InvLengthSq);
		if (Off.SizeSquared() >= Point.RoomSq[Slot])
		{
			continue; // As good as always, and this runs some thousand times a frame
		}
		// SlowDown sees to it that an arm swinging through moves the strand aside and does not fling it.
		const bool bOwnSide = !bBehind || !Capsule.bArm;
		Point.AtCm += WayOut(Off, Point.Room[Slot], bOwnSide, NotToward);
	}
}

void FMurimHeroHair::ClearLink(FPoint& Point, const FPoint& Above, bool bBehind) const
{
	for (int32 Slot = 0; Slot < Capsules.Num(); ++Slot)
	{
		const FCapsule& Capsule = Capsules[Slot];
		if (!Capsule.bArm)
		{
			continue;
		}
		const FVector Middle = 0.5 * (Point.AtCm + Above.AtCm);
		const FVector Off = Middle - NearestOnCapsule(Middle, Capsule.A, Capsule.Delta, Capsule.InvLengthSq);
		if (Off.SizeSquared() < Point.LinkRoomSq[Slot])
		{
			const FVector Way = WayOut(Off, Point.LinkRoom[Slot], !bBehind, -Shoulders.Ahead);
			Point.AtCm += 2.0 * Way;
		}
	}
}

void FMurimHeroHair::StayNear(FPoint& Point, bool bBehind, double RestAlpha) const
{
	const auto Over = [](double Value, double Free, double Soft)
	{ return Value > Free ? Value - Free - Soft * (1.0 - FMath::Exp((Free - Value) / Soft)) : 0.0; };
	const FVector Home = FMath::Lerp(Point.OldRestCm, Point.RestCm, RestAlpha);
	const FVector& Right = Shoulders.Right;
	const double Aside = FVector::DotProduct(Point.AtCm - Home, Right);
	Point.AtCm -= Right * (FMath::Sign(Aside) * Over(FMath::Abs(Aside), GFreeAsideCm, GSoftAsideCm));
	if (bBehind)
	{
		const double Ahead = FVector::DotProduct(Point.AtCm - Shoulders.AtCm, Shoulders.Ahead);
		Point.AtCm -= Shoulders.Ahead * (Over(Ahead, Point.MostAhead + GFreeAheadCm, GSoftAheadCm) * Point.BackShare);
		// It trails behind her as she sets off. Heavy hair does not stand out level.
		const double Behind = FVector::DotProduct(Home - Point.AtCm, Shoulders.Ahead);
		Point.AtCm += Shoulders.Ahead * Over(Behind, GFreeTrailCm, GSoftTrailCm);
	}
}

void FMurimHeroHair::LimitBend(FChain& Chain, int32 Index, double MoreRad) const
{
	if (Index < 2)
	{
		return;
	}
	// The bend of the combed shape and the swing add up. Together they still make a curve and never a hook.
	const FPoint& Above = Chain.Points[Index - 1];
	FPoint& Point = Chain.Points[Index];
	Point.AtCm = Unfold(Chain.Points[Index - 2].AtCm, Above.AtCm, Point.AtCm, Above.MostBendRad + MoreRad);
}

void FMurimHeroHair::Bend(FChain& Chain, int32 Index, double RestAlpha) const
{
	FPoint& Point = Chain.Points[Index];
	const FPoint& Above = Chain.Points[Index - 1];
	const auto RestAt = [&Chain, RestAlpha](int32 At)
	{ return FMath::Lerp(Chain.Points[At].OldRestCm, Chain.Points[At].RestCm, RestAlpha); };
	FVector Combed = (RestAt(Index) - RestAt(Index - 1)).GetSafeNormal();
	if (Index > 1)
	{
		const FVector AboveCombed = (RestAt(Index - 1) - RestAt(Index - 2)).GetSafeNormal();
		const FVector AboveNow = (Above.AtCm - Chain.Points[Index - 2].AtCm).GetSafeNormal();
		Combed = FQuat::FindBetweenNormals(AboveCombed, AboveNow).RotateVector(Combed);
	}
	FVector Now = (Point.AtCm - Above.AtCm).GetSafeNormal(UE_SMALL_NUMBER, Combed);
	const double Dot = FMath::Clamp(FVector::DotProduct(Combed, Now), -1.0, 1.0);
	if (Dot < Point.CosBendLimit)
	{
		const double Angle = FMath::Acos(Dot);
		if (Angle > Point.BendLimitRad)
		{
			const FQuat Whole = FQuat::FindBetweenNormals(Combed, Now);
			Now = FQuat::Slerp(FQuat::Identity, Whole, Point.BendLimitRad / Angle).RotateVector(Combed);
		}
	}
	Point.AtCm = Above.AtCm + Now * Point.LengthCm;
	LimitBend(Chain, Index);
}

void FMurimHeroHair::Swing(FChain& Chain, const FVector& Pull, double RestAlpha, double RestShare) const
{
	const double Keep = FMath::Exp(-GDampingPerSec * StepSec);
	FPoint& Root = Chain.Points[0];
	Root.LastCm = Root.AtCm;
	Root.AtCm = FMath::Lerp(Root.OldRestCm, Root.RestCm, RestAlpha);
	for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
	{
		FPoint& Point = Chain.Points[Index];
		const FVector Home = FMath::Lerp(Point.OldRestCm, Point.RestCm, RestAlpha);
		const double Stiffness = FMath::Lerp(GRootStiffness, GTipStiffness, Point.Depth);
		const FVector Ride = (Point.RestCm - Point.OldRestCm) * (RestShare * GRideShare);
		Point.AtCm += Ride;
		Point.LastCm += Ride;
		const FVector Speed = (Point.AtCm - Point.LastCm) * Keep;
		Point.LastCm = Point.AtCm;
		const FVector Sag = FMath::Lerp(HeadSag, BackSag, Point.BackShare);
		Point.AtCm += Speed + (Pull + Sag + (Home - Point.AtCm) * Stiffness) * (StepSec * StepSec);
	}
}

void FMurimHeroHair::KeepTogether()
{
	for (const FLink& Link : Links)
	{
		FVector& A = Chains[Link.ChainA].Points[Link.Point].AtCm;
		FVector& B = Chains[Link.ChainB].Points[Link.Point].AtCm;
		const FVector Off = B - A;
		const double Far = Off.Size();
		const double Fits = FMath::Clamp(Far, Link.ApartCm * GClosestShare, Link.ApartCm * GWidestShare);
		if (Far > 1.0e-3)
		{
			const FVector Half = Off * (0.5 * (Far - Fits) / Far);
			A += Half;
			B -= Half;
		}
	}
}

void FMurimHeroHair::Settle(double RestAlpha)
{
	for (int32 Pass = 0; Pass < GPasses; ++Pass)
	{
		KeepTogether();
		for (FChain& Chain : Chains)
		{
			for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
			{
				// The body has the last word, and then only the length is put right.
				FPoint& Point = Chain.Points[Index];
				StayNear(Point, Chain.bBehind, RestAlpha);
				Bend(Chain, Index, RestAlpha);
				PushOut(Point, Chain.bBehind);
				ClearLink(Point, Chain.Points[Index - 1], Chain.bBehind);
				const FVector& Above = Chain.Points[Index - 1].AtCm;
				const FVector Way = (Point.AtCm - Above).GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
				Point.AtCm = Above + Way * Point.LengthCm;
				if (Index + 1 == Chain.Points.Num())
				{
					// Nothing hangs below the tip that would straighten it again.
					LimitBend(Chain, Index, GPushedFoldRad);
				}
			}
		}
	}
}

void FMurimHeroHair::SlowDown(FChain& Chain) const
{
	for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
	{
		FPoint& Point = Chain.Points[Index];
		const FVector Moved = Point.AtCm - Point.LastCm;
		const FVector& Above = Chain.Points[Index - 1].AtCm;
		const FVector Slowed = Point.LastCm + Moved.GetClampedToMaxSize(GFastestCmPerSec * StepSec);
		// Slower it would pass through her shoulder where it had jumped over it. So it may still give way a little.
		Point.AtCm = Slowed;
		PushOut(Point, Chain.bBehind);
		ClearLink(Point, Chain.Points[Index - 1], Chain.bBehind);
		Point.AtCm = Slowed + (Point.AtCm - Slowed).GetClampedToMaxSize(GGiveWayCmPerSec * StepSec);
		const FVector Way = (Point.AtCm - Above).GetSafeNormal(UE_SMALL_NUMBER, FVector::DownVector);
		Point.AtCm = Above + Way * Point.LengthCm;
		// The point above has moved on. This one may lag behind it, but not fold.
		LimitBend(Chain, Index, GPushedFoldRad);
	}
}

void FMurimHeroHair::Substep(const FVector& Pull, double RestAlpha, double RestShare)
{
	for (FChain& Chain : Chains)
	{
		Swing(Chain, Pull, RestAlpha, RestShare);
	}
	Settle(RestAlpha);
	for (FChain& Chain : Chains)
	{
		SlowDown(Chain);
		for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
		{
			// A push off the shoulder or a limit reached must not turn into a whip on the next step.
			FPoint& Point = Chain.Points[Index];
			const FVector Moved = Point.AtCm - Point.LastCm;
			Point.LastCm = Point.AtCm - Moved.GetClampedToMaxSize(GMaxSpeedCmPerSec * StepSec);
			Point.EarlierOffCm = Point.OffCm;
			const FVector Off = Point.AtCm - FMath::Lerp(Point.OldRestCm, Point.RestCm, RestAlpha);
			Point.OffCm = Chain.bBehind ? Off : FMath::Lerp(Point.EarlierOffCm, Off, GFaceLockResponse);
		}
	}
}

FVector FMurimHeroHair::FindPull(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input,
                                 const TArray<FTransform>& Component)
{
	const FVector Speed = (Input.ComponentToWorld.GetLocation() - LastToWorld.GetLocation()) / SinceSec;
	FVector Pull = (LastSpeed - Speed) / SinceSec * GBodyShare;
	Pull.Z = FMath::Clamp(Pull.Z, -200.0, 200.0); // A step up is not a leap
	Pull = Pull.GetClampedToMaxSize(GMaxBodyPull);
	LastSpeed = Speed;
	Pull += Input.WindCmPerSec2 - FVector(Speed.X, Speed.Y, Speed.Z * 0.5) * GAirPerSec;
	Pull = Input.ComponentToWorld.GetRotation().UnrotateVector(Pull);
	// The combed shape already hangs under gravity. Only the lean of what carries it changes that.
	const auto Sag = [&](int32 Bone)
	{
		const FQuat Lean = Component[Bone].GetRotation() * Rig.RefComponent[Bone].GetRotation().Inverse();
		return (Lean.RotateVector(FVector::UpVector) - FVector::UpVector) * (GHairGravityCmPerSec2 * GSagShare);
	};
	HeadSag = Rig.Head != INDEX_NONE ? Sag(Rig.Head) : FVector::ZeroVector;
	BackSag = Chest != INDEX_NONE ? Sag(Chest) : HeadSag;
	if (Chest != INDEX_NONE)
	{
		// Leaning forward lays the hair down on her back, and the back carries it. Only away from it is a free fall.
		const double Into = FVector::DotProduct(BackSag, NewShoulders.Ahead);
		BackSag -= NewShoulders.Ahead * (FMath::Max(0.0, Into) * GCarriedShare);
	}
	return Pull.GetClampedToMaxSize(GMaxPull);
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

/** A passing shoulder can catch the tip between simulation steps. Swing the last two links together so the
 *  catch does not put a hook in the end. This only changes the pose shown this frame.
 */
void FMurimHeroHair::ClearShoulder(FChain& Chain) const
{
	if (Chain.bBehind || Chain.Points.Num() < 3)
	{
		return;
	}
	FPoint& Tip = Chain.Points.Last();
	FPoint& Above = Chain.Points.Last(1);
	for (int32 Slot = 0; Slot < Capsules.Num(); ++Slot)
	{
		const FCapsule& Capsule = Capsules[Slot];
		if (!Capsule.bArm)
		{
			continue;
		}
		const FVector Off =
		    Tip.ShownCm - NearestOnCapsule(Tip.ShownCm, Capsule.NewA, Capsule.NewDelta, Capsule.NewInvLengthSq);
		const double Room = FMath::Min(Tip.Room[Slot], GFaceLockRoomCm);
		if (Off.SizeSquared() < Room * Room)
		{
			const FVector& Pivot = Chain.Points.Last(2).ShownCm;
			const FVector Reach = Tip.ShownCm - Pivot;
			const FVector Across = FVector::VectorPlaneProject(Off, Reach.GetSafeNormal());
			const FVector Lift = Across.GetSafeNormal(UE_SMALL_NUMBER, NewShoulders.Ahead) * (Room - Off.Size());
			const FQuat Swing = FQuat::FindBetweenVectors(Reach, Reach + Lift);
			Tip.ShownCm = Pivot + Swing.RotateVector(Reach);
			Above.ShownCm = Pivot + Swing.RotateVector(Above.ShownCm - Pivot);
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
	if (Input.Dt <= 0.0 || !bSettled)
	{
		SetDown();
		LastToWorld = Input.ComponentToWorld;
		SinceSec = 0.0;
	}
	else
	{
		Owed += Input.Dt;
		SinceSec += Input.Dt;
		if (Owed >= StepSec * (1.0 - 1.0e-4)) // Until then the body's movement waits for the step that will use it
		{
			CatchUp(Rig, Input, InOutComponent);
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
			ClearShoulder(Chain);
			// Interpolation can add a corner anywhere along a lock during a sharp turn.
			for (int32 Index = 2; Index < Chain.Points.Num(); ++Index)
			{
				const FPoint& Above = Chain.Points[Index - 1];
				FPoint& Point = Chain.Points[Index];
				Point.ShownCm = Unfold(Chain.Points[Index - 2].ShownCm, Above.ShownCm, Point.ShownCm,
				                       Above.MostBendRad + GPushedFoldRad);
			}
		}
	}
	for (const FChain& Chain : Chains)
	{
		Turn(Rig, Chain, Local, InOutComponent);
	}
}

void FMurimHeroHair::CatchUp(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input,
                             const TArray<FTransform>& Component)
{
	const FVector Pull = FindPull(Rig, Input, Component);
	const double Turned = FRotator::NormalizeAxis(Input.ComponentToWorld.Rotator().Yaw - LastToWorld.Rotator().Yaw);
	LastToWorld = Input.ComponentToWorld;
	SinceSec = 0.0;
	const int32 Due = FMath::Max(1, FMath::FloorToInt32(Owed / StepSec + 1.0e-4));
	const int32 Steps = FMath::Min(Due, GMaxSubsteps);
	// The old body is as old as the time that is owed, and the steps cover only their own part of it.
	const double Covered = Due > Steps ? 1.0 : FMath::Min(1.0, Steps * StepSec / Owed);
	Owed = FMath::Max(0.0, Owed - Due * StepSec);
	const FQuat Lag = MurimHeroMath::YawQuat(-FMath::Clamp(Turned, -30.0, 30.0) * GTurnShare / Steps);
	for (int32 Index = 0; Index < Steps; ++Index)
	{
		const double Alpha = Covered * (Index + 1) / Steps;
		PlaceCapsules(Alpha);
		for (FChain& Chain : Chains)
		{
			for (int32 At = 1; At < Chain.Points.Num(); ++At)
			{
				Chain.Points[At].AtCm = Lag.RotateVector(Chain.Points[At].AtCm);
				Chain.Points[At].LastCm = Lag.RotateVector(Chain.Points[At].LastCm);
			}
		}
		Substep(Pull, Alpha, Covered / Steps);
	}
	TakeOver(Covered);
}

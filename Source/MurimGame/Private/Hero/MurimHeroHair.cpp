#include "Hero/MurimHeroHair.h"

namespace
{
constexpr double GGravityCmPerSec2 = 980.0;
constexpr double GAirPerSec = 0.25; // Drag, per unit of speed through the air
constexpr double GBodyShare = 0.22; // How much of the body's own change of speed the hair feels
constexpr double GMaxBodyPull = 380.0;
constexpr double GMaxPull = 520.0;
constexpr double GTurnShare = 0.18;      // How much of a turn the hair is left behind by
constexpr double GRootStiffness = 120.0; // Per second squared, toward the combed shape
constexpr double GTipStiffness = 52.0;
constexpr double GDampingPerSec = 12.5;     // Close to critical, so it follows and settles without swinging through
constexpr double GRideShare = 0.86;         // How much of the head's own movement the strands ride along with
constexpr double GMaxSpeedCmPerSec = 230.0; // Against the head
constexpr double GMaxPushCmPerSec = 140.0;
constexpr double GSideBySideCm = 13.0; // Strands combed closer than this belong to one mass
constexpr double GClosestShare = 0.80; // How far that mass may bunch or spread
constexpr double GWidestShare = 1.12;
constexpr double GRootBendDeg = 22.0;
constexpr double GTipBendDeg = 15.0;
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

void FMurimHeroHair::AddCapsule(const FMurimHeroRig& Rig, const TCHAR* From, const TCHAR* To, double RadiusCm)
{
	FCapsule Capsule;
	Capsule.From = Rig.Find(From);
	Capsule.To = Rig.Find(To);
	Capsule.RadiusCm = RadiusCm;
	if (Capsule.From != INDEX_NONE && Capsule.To != INDEX_NONE)
	{
		Capsules.Add(Capsule);
	}
}

/** Radii measured on her model: the back lies 8.5 cm behind the spine and an arm is 9 to 10 cm across. */
void FMurimHeroHair::AddCapsules(const FMurimHeroRig& Rig)
{
	Capsules.Reset();
	AddCapsule(Rig, TEXT("head"), TEXT("head"), 9.0);
	AddCapsule(Rig, TEXT("neck_01"), TEXT("head"), 5.5);
	AddCapsule(Rig, TEXT("spine_03"), TEXT("neck_01"), 8.5);
	AddCapsule(Rig, TEXT("pelvis"), TEXT("spine_03"), 8.5);
	AddCapsule(Rig, TEXT("upperarm_l"), TEXT("lowerarm_l"), 4.8);
	AddCapsule(Rig, TEXT("upperarm_r"), TEXT("lowerarm_r"), 4.8);
	if (!Capsules.IsEmpty() && Capsules[0].From == Rig.Head && Rig.Head != INDEX_NONE)
	{
		const FQuat Head = Rig.RefComponent[Rig.Head].GetRotation();
		const FVector Forward = MurimHeroMath::YawQuat(Rig.ForwardYawDeg).GetForwardVector();
		Capsules[0].FromOffset = Head.UnrotateVector(FVector(0.0, 0.0, 6.0) + Forward);
		Capsules[0].ToOffset = Head.UnrotateVector(FVector(0.0, 0.0, 13.0));
	}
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
	FindRest(Rig, Rig.RefLocal, Component);
	FindLinks();
	for (FChain& Chain : Chains)
	{
		for (int32 Index = 0; Index < Chain.Points.Num(); ++Index)
		{
			FPoint& Point = Chain.Points[Index];
			Point.Depth = static_cast<double>(Index) / (Chain.Points.Num() - 1);
			Point.LengthCm = Index == 0 ? 0.0 : FVector::Dist(Point.RestCm, Chain.Points[Index - 1].RestCm);
			for (int32 Slot = 0; Slot < FMath::Min(Capsules.Num(), 6); ++Slot)
			{
				// Hair combed closer than a capsule's surface keeps its own distance and is not pushed off it.
				const FVector Core = NearestOnSegment(Point.RestCm, Capsules[Slot].A, Capsules[Slot].B);
				Point.Room[Slot] = FMath::Min(Capsules[Slot].RadiusCm, FVector::Dist(Point.RestCm, Core));
			}
		}
	}
}

void FMurimHeroHair::MoveCapsules(const TArray<FTransform>& Component)
{
	for (FCapsule& Capsule : Capsules)
	{
		Capsule.OldA = Capsule.NewA;
		Capsule.OldB = Capsule.NewB;
		Capsule.NewA = Component[Capsule.From].TransformPosition(Capsule.FromOffset);
		Capsule.NewB = Component[Capsule.To].TransformPosition(Capsule.ToOffset);
	}
}

void FMurimHeroHair::PlaceCapsules(double Alpha)
{
	for (FCapsule& Capsule : Capsules)
	{
		Capsule.A = FMath::Lerp(Capsule.OldA, Capsule.NewA, Alpha);
		Capsule.B = FMath::Lerp(Capsule.OldB, Capsule.NewB, Alpha);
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
			Chain.Points[Index].OldRestCm = Chain.Points[Index].RestCm;
			Chain.Points[Index].RestCm = Component[Bone].GetLocation();
		}
		FPoint& Tip = Chain.Points.Last();
		Tip.OldRestCm = Tip.RestCm;
		Tip.RestCm = Component[Chain.Bones.Last()].TransformPosition(Chain.TipLocal);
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
	Owed = 0.0;
	LastSpeed = FVector::ZeroVector;
	bSettled = true;
}

void FMurimHeroHair::PushOut(FPoint& Point) const
{
	for (int32 Slot = 0; Slot < FMath::Min(Capsules.Num(), 6); ++Slot)
	{
		const FVector Core = NearestOnSegment(Point.AtCm, Capsules[Slot].A, Capsules[Slot].B);
		const FVector Off = Point.AtCm - Core;
		const double Far = Off.Size();
		if (Far < Point.Room[Slot] && Far > 1.0e-3)
		{
			// An arm swinging through moves the strand aside. It does not fling it.
			Point.AtCm += Off * (FMath::Min(Point.Room[Slot] - Far, GMaxPushCmPerSec * StepSec) / Far);
		}
	}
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
	const double Limit = FMath::DegreesToRadians(FMath::Lerp(GRootBendDeg, GTipBendDeg, Point.Depth));
	const double Angle = FMath::Acos(FMath::Clamp(FVector::DotProduct(Combed, Now), -1.0, 1.0));
	if (Angle > Limit)
	{
		const FQuat Whole = FQuat::FindBetweenNormals(Combed, Now);
		Now = FQuat::Slerp(FQuat::Identity, Whole, Limit / Angle).RotateVector(Combed);
	}
	Point.AtCm = Above.AtCm + Now * Point.LengthCm;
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
		Point.AtCm += Speed + (Pull + (Home - Point.AtCm) * Stiffness) * (StepSec * StepSec);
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

void FMurimHeroHair::Substep(const FVector& Pull, double RestAlpha, double RestShare)
{
	for (FChain& Chain : Chains)
	{
		Swing(Chain, Pull, RestAlpha, RestShare);
	}
	for (int32 Pass = 0; Pass < 4; ++Pass)
	{
		KeepTogether();
		for (FChain& Chain : Chains)
		{
			for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
			{
				PushOut(Chain.Points[Index]);
				Bend(Chain, Index, RestAlpha);
			}
		}
	}
	for (FChain& Chain : Chains)
	{
		for (int32 Index = 1; Index < Chain.Points.Num(); ++Index)
		{
			// A push off the shoulder or a limit reached must not turn into a whip on the next step.
			FPoint& Point = Chain.Points[Index];
			const FVector Moved = Point.AtCm - Point.LastCm;
			Point.LastCm = Point.AtCm - Moved.GetClampedToMaxSize(GMaxSpeedCmPerSec * StepSec);
		}
	}
}

FVector FMurimHeroHair::FindPull(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input,
                                 const TArray<FTransform>& Component)
{
	const FVector Speed = (Input.ComponentToWorld.GetLocation() - LastToWorld.GetLocation()) / Input.Dt;
	FVector Pull = (LastSpeed - Speed) / Input.Dt * GBodyShare;
	Pull.Z = FMath::Clamp(Pull.Z, -200.0, 200.0); // A step up is not a leap
	Pull = Pull.GetClampedToMaxSize(GMaxBodyPull);
	LastSpeed = Speed;
	Pull += Input.WindCmPerSec2 - FVector(Speed.X, Speed.Y, Speed.Z * 0.5) * GAirPerSec;
	Pull = Input.ComponentToWorld.GetRotation().UnrotateVector(Pull);
	if (Rig.Head != INDEX_NONE)
	{
		// The combed shape already hangs under gravity. Only the lean of the head changes that.
		const FQuat Lean = Component[Rig.Head].GetRotation() * Rig.RefComponent[Rig.Head].GetRotation().Inverse();
		Pull += (Lean.RotateVector(FVector::UpVector) - FVector::UpVector) * (GGravityCmPerSec2 * 0.5);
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

void FMurimHeroHair::Step(const FMurimHeroRig& Rig, const FMurimHeroHairInput& Input, const TArray<FTransform>& Local,
                          TArray<FTransform>& InOutComponent)
{
	if (Chains.IsEmpty())
	{
		return;
	}
	FindRest(Rig, Local, InOutComponent);
	MoveCapsules(InOutComponent);
	if (Input.Dt <= 0.0 || !bSettled)
	{
		SetDown();
		LastToWorld = Input.ComponentToWorld;
		return;
	}
	const FVector Pull = FindPull(Rig, Input, InOutComponent);
	const double Turned = FRotator::NormalizeAxis(Input.ComponentToWorld.Rotator().Yaw - LastToWorld.Rotator().Yaw);
	LastToWorld = Input.ComponentToWorld;
	Owed += Input.Dt;
	int32 Steps = FMath::FloorToInt32(Owed / StepSec + 1.0e-4);
	Owed = FMath::Max(0.0, Owed - Steps * StepSec);
	Steps = FMath::Min(Steps, GMaxSubsteps);
	const FQuat Lag = MurimHeroMath::YawQuat(-FMath::Clamp(Turned, -30.0, 30.0) * GTurnShare / FMath::Max(Steps, 1));
	for (int32 Index = 0; Index < Steps; ++Index)
	{
		const double Alpha = static_cast<double>(Index + 1) / Steps;
		PlaceCapsules(Alpha);
		for (FChain& Chain : Chains)
		{
			for (int32 At = 1; At < Chain.Points.Num(); ++At)
			{
				Chain.Points[At].AtCm = Lag.RotateVector(Chain.Points[At].AtCm);
				Chain.Points[At].LastCm = Lag.RotateVector(Chain.Points[At].LastCm);
			}
		}
		Substep(Pull, Alpha, 1.0 / Steps);
	}
	for (FChain& Chain : Chains)
	{
		for (FPoint& Point : Chain.Points)
		{
			// Shown one step behind, so that time left over between frames can be blended in.
			Point.ShownCm = FMath::Lerp(Point.LastCm, Point.AtCm, FMath::Min(1.0, Owed / StepSec));
		}
		Turn(Rig, Chain, Local, InOutComponent);
	}
}

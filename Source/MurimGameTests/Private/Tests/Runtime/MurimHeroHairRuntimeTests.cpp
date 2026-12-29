#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Hero/MurimHeroHair.h"
#include "Misc/AutomationTest.h"

/** Her loose hair on its own: a bare skeleton moved by formulas, so that every rate sees the very same body. */
namespace MurimHeroHairTests
{
constexpr EAutomationTestFlags Flags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
                                       EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

constexpr double Rates[] = {30.0, 60.0, 120.0, 240.0};
constexpr double MostTurnDegPerSec = 1100.0;     // Of one joint against the one above
constexpr double MostChangeDegPerSec2 = 26000.0; // How fast that may change, over a step of the hair or longer
constexpr double MostInsideCm = 2.0;             // As in HairOnBody. The strands reach 3 to 4 cm around a joint
// Upright at a sprint the ends of her hair stream 19.7 cm behind their comb. The lead reference has hair as the largest
// moving shape in the picture. Hers is longer and heavier and stays lower.
constexpr double LeastTrailCm = 16.0;
constexpr double MostTrailCm = 22.0;
constexpr double MostBendDeg = 45.0; // Of one joint beyond its comb, as in HairAtStarts

struct FJoint
{
	const TCHAR* Name;
	const TCHAR* Parent;
	FVector At; // Ahead, to her right and up
};

const FJoint Trunk[] = {
    {TEXT("root"), nullptr, {0.0, 0.0, 0.0}},
    {TEXT("pelvis"), TEXT("root"), {1.6, 0.0, 87.0}},
    {TEXT("spine_01"), TEXT("pelvis"), {2.3, 0.0, 96.1}},
    {TEXT("spine_03"), TEXT("spine_01"), {2.3, 0.0, 104.0}},
    {TEXT("spine_05"), TEXT("spine_03"), {1.9, 0.0, 115.2}},
    {TEXT("upperarm_l"), TEXT("spine_05"), {-0.5, -14.0, 128.4}},
    {TEXT("lowerarm_l"), TEXT("upperarm_l"), {-1.0, -28.0, 107.0}},
    {TEXT("upperarm_r"), TEXT("spine_05"), {-0.5, 14.0, 128.4}},
    {TEXT("lowerarm_r"), TEXT("upperarm_r"), {-1.0, 28.0, 107.0}},
    {TEXT("neck_01"), TEXT("spine_05"), {-1.0, 0.0, 135.6}},
    {TEXT("neck_02"), TEXT("neck_01"), {0.8, 0.0, 140.3}},
    {TEXT("head"), TEXT("neck_02"), {2.4, 0.0, 144.7}},
};

struct FLock
{
	const TCHAR* Name;
	TArray<FVector> At;
};

/** Both sides are alike here, so a turn to the left and one to the right have to look the same. */
const FLock Locks[] = {
    {TEXT("hair_back"),
     {{-8.5, 0.0, 147.0},
      {-10.0, 0.0, 139.5},
      {-10.8, 0.0, 132.0},
      {-11.2, 0.0, 124.5},
      {-10.8, 0.0, 116.5},
      {-10.6, 0.0, 108.5}}},
    {TEXT("hair_backl"),
     {{-7.5, -4.2, 147.0},
      {-9.2, -4.8, 139.5},
      {-10.0, -5.2, 132.0},
      {-10.4, -5.4, 124.5},
      {-10.2, -5.6, 116.5},
      {-10.2, -5.8, 108.5}}},
    {TEXT("hair_backr"),
     {{-7.5, 4.2, 147.0},
      {-9.2, 4.8, 139.5},
      {-10.0, 5.2, 132.0},
      {-10.4, 5.4, 124.5},
      {-10.2, 5.6, 116.5},
      {-10.2, 5.8, 108.5}}},
    {TEXT("hair_outl"),
     {{-4.0, -7.4, 147.0},
      {-6.2, -9.3, 139.5},
      {-7.8, -10.4, 132.0},
      {-8.8, -11.2, 124.5},
      {-9.2, -12.0, 116.5},
      {-9.6, -12.7, 108.5}}},
    {TEXT("hair_outr"),
     {{-4.0, 7.4, 147.0},
      {-6.2, 9.3, 139.5},
      {-7.8, 10.4, 132.0},
      {-8.8, 11.2, 124.5},
      {-9.2, 12.0, 116.5},
      {-9.6, 12.7, 108.5}}},
    {TEXT("hair_sidel"),
     {{7.0, -7.0, 153.0}, {5.0, -7.8, 148.0}, {3.3, -8.4, 143.0}, {2.6, -8.9, 137.5}, {3.4, -9.5, 132.0}}},
    {TEXT("hair_sider"),
     {{7.0, 7.0, 153.0}, {5.0, 7.8, 148.0}, {3.3, 8.4, 143.0}, {2.6, 8.9, 137.5}, {3.4, 9.5, 132.0}}},
};

FMurimHeroRig MakeRig()
{
	TArray<FName> Names;
	TArray<int32> Parents;
	TArray<FTransform> Component;
	TArray<FTransform> Local;
	const auto Add = [&](const FName& Name, int32 Parent, const FVector& At)
	{
		const int32 Bone = Names.Num();
		Names.Add(Name);
		Parents.Add(Parent);
		// Awkward axes, as an imported mesh has them.
		const FQuat Axes(FVector(1.0, 2.0, 0.5).GetSafeNormal(), Bone == 0 ? 0.0 : 0.7 * Bone);
		Component.Add(FTransform(Axes, At));
		Local.Add(Bone == 0 ? Component[0] : Component[Bone].GetRelativeTransform(Component[Parent]));
	};
	for (const FJoint& Joint : Trunk)
	{
		Add(FName(Joint.Name), Joint.Parent ? Names.IndexOfByKey(FName(Joint.Parent)) : INDEX_NONE, Joint.At);
	}
	const int32 Head = Names.Num() - 1;
	for (const FLock& Lock : Locks)
	{
		for (int32 Index = 0; Index < Lock.At.Num(); ++Index)
		{
			Add(FName(*FString::Printf(TEXT("%s_%02d"), Lock.Name, Index + 1)), Index == 0 ? Head : Names.Num() - 1,
			    Lock.At[Index]);
		}
	}
	FMurimHeroRig Rig;
	Rig.Build(Names, Parents, Local); // Without legs. The hair needs none
	return Rig;
}

/** Her body at one moment, in degrees and centimetres. */
struct FBody
{
	double Speed = 0.0; // Along the way she faces
	double Facing = 0.0;
	double Lean = 0.0; // Of the chest. The hips take half of it, and the head stays level
	double Twist = 0.0;
	double HeadTwist = 0.0;
	double Arms = 0.0;    // The left one ahead, the right one behind
	double LetDown = 0.0; // Both arms, from where the reference pose spreads them toward her sides
	double Rise = 0.0;    // Of the whole body off the ground
	double Dip = 0.0;     // Of the hips and all they carry
};

double Over(double Sec, double From, double Lasts)
{
	return MurimHeroMath::Ease((Sec - From) / Lasts);
}

enum class EMove : uint8
{
	Start,
	Stop,
	CornerRight,
	CornerLeft,
	TurnBack,
	Jump,
	Arms,
	Count
};

const TCHAR* const MoveNames[] = {
    TEXT("start"),     TEXT("stop"), TEXT("corner to the right"), TEXT("corner to the left"),
    TEXT("turn back"), TEXT("jump"), TEXT("arms swinging past")};
constexpr double EventSec = 1.5;    // The start is at 0.3 s, and by now she runs steadily
constexpr double LowArmsDeg = 25.0; // Leaves them some 10 degrees off her sides and all but straight, as she runs

FBody BodyAt(EMove Move, bool bSprint, double Sec)
{
	FBody Body;
	if (Move == EMove::Arms)
	{
		Body.Arms = 70.0 * Over(Sec, 0.3, 0.4) * FMath::Sin((Sec - 0.3) * 12.0);
		Body.Twist =
		    30.0 * Over(Sec, 0.3, 0.4) * FMath::Sin((Sec - 0.3) * 12.0 + 0.8); // Brings the outer locks to the arms
		return Body;
	}
	const double Top = bSprint ? 590.0 : 380.0;
	const double Since = Sec - EventSec;
	const double Stopped = Move == EMove::Stop ? Over(Since, 0.0, 0.25) : 0.0;
	const double Goes = Over(Sec, 0.3, 0.35) * (1.0 - Stopped);
	const double Stride = UE_DOUBLE_PI * (bSprint ? 3.75 : 3.0) * Sec;
	Body.Speed = Top * Goes;
	Body.Lean = (bSprint ? 20.0 : 10.0) * Goes +
	            (bSprint ? 24.0 : 12.0) * (Over(Sec, 0.3, 0.2) - Over(Sec, 0.55, 0.3)) +
	            2.0 * Goes * FMath::Sin(2.0 * Stride);
	Body.Twist = (bSprint ? 22.0 : 12.0) * Goes * FMath::Sin(Stride);
	Body.Arms = (bSprint ? 50.0 : 35.0) * Goes * FMath::Sin(Stride);
	Body.Dip = 3.0 * Goes * FMath::Sin(2.0 * Stride + 1.0);
	if (Move == EMove::Stop)
	{
		Body.Lean -= (bSprint ? 14.0 : 8.0) * (Over(Since, 0.05, 0.12) - Over(Since, 0.2, 0.3));
	}
	else if (Move == EMove::CornerRight || Move == EMove::CornerLeft || Move == EMove::TurnBack)
	{
		const bool bBack = Move == EMove::TurnBack;
		const double Way = Move == EMove::CornerLeft ? -1.0 : 1.0;
		const double Whole = (bBack ? 180.0 : 90.0) * Way;
		// At its fastest 600 degrees a second at a jog and 520 at a sprint. The movement model turns her no faster.
		const double Lasts = bBack ? 0.36 : bSprint ? 0.26 : 0.225;
		// The chest is a little ahead of the feet, and the head ahead of the chest.
		Body.Facing = Whole * Over(Since, 0.0, Lasts);
		Body.Twist += Whole * Over(Since, -0.04, Lasts) - Body.Facing;
		Body.HeadTwist = Whole * Over(Since, -0.07, Lasts) - Body.Facing;
		Body.Speed *= bBack ? 1.0 - Over(Since, 0.0, 0.2) + Over(Since, 0.25, 0.35) : 1.0;
		Body.Lean -= bBack ? 25.0 * (Over(Since, 0.0, 0.15) - Over(Since, 0.2, 0.25)) : 0.0;
	}
	else if (Move == EMove::Jump)
	{
		const double Air = FMath::Clamp(Since / 0.6, 0.0, 1.0);
		Body.Rise = 4.0 * 45.0 * Air * (1.0 - Air);
		Body.Dip -= 12.0 * (Over(Since, 0.58, 0.1) - Over(Since, 0.7, 0.3));
		Body.Lean += 15.0 * (Over(Since, 0.58, 0.12) - Over(Since, 0.75, 0.3));
	}
	return Body;
}

void PoseAt(const FMurimHeroRig& Rig, const FBody& Body, TArray<FTransform>& OutLocal, TArray<FTransform>& OutComponent)
{
	OutLocal = Rig.RefLocal;
	OutComponent = Rig.RefComponent;
	const auto Turned = [](double Twist, double Lean)
	{ return MurimHeroMath::YawQuat(Twist) * FQuat(FVector::RightVector, FMath::DegreesToRadians(Lean)); };
	const auto Arm = [&](double Swing, double Way)
	{
		return Turned(Body.Twist, Body.Lean - Swing) *
		       FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Body.LetDown * Way));
	};
	struct FSet
	{
		const TCHAR* Bone;
		FQuat Turn;
	};
	const FSet Sets[] = {{TEXT("pelvis"), Turned(0.2 * Body.Twist, 0.5 * Body.Lean)},
	                     {TEXT("spine_03"), Turned(0.6 * Body.Twist, 0.8 * Body.Lean)},
	                     {TEXT("spine_05"), Turned(Body.Twist, Body.Lean)},
	                     {TEXT("neck_01"), Turned(0.5 * (Body.Twist + Body.HeadTwist), 0.6 * Body.Lean)},
	                     {TEXT("head"), Turned(Body.HeadTwist, 0.0)},
	                     {TEXT("upperarm_l"), Arm(Body.Arms, 1.0)},
	                     {TEXT("upperarm_r"), Arm(-Body.Arms, -1.0)}};
	for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
	{
		const int32 Parent = Rig.Parents[Bone];
		OutComponent[Bone] = Parent == INDEX_NONE ? OutLocal[Bone] : OutLocal[Bone] * OutComponent[Parent];
		for (const FSet& Set : Sets)
		{
			if (Rig.Names[Bone] == FName(Set.Bone))
			{
				OutComponent[Bone].SetRotation(Set.Turn * Rig.RefComponent[Bone].GetRotation());
				OutComponent[Bone].SetLocation(OutComponent[Bone].GetLocation() +
				                               FVector(0.0, 0.0, Bone == Rig.Pelvis ? Body.Dip : 0.0));
				OutLocal[Bone] = OutComponent[Bone].GetRelativeTransform(OutComponent[Parent]);
			}
		}
	}
}

/** Plays a move at one rate and hands every frame to whoever watches. */
class FPlay
{
public:
	explicit FPlay(const FMurimHeroRig& InRig) : Rig(InRig)
	{
		Hair.Init(Rig);
	}

	void Step(const FBody& Body, double Dt)
	{
		PoseAt(Rig, Body, Local, Pose);
		// By the mean of the frame, as the movement model does it. By its end every rate would take another way.
		PlaceCm += MurimHeroMath::YawQuat(0.5 * (Body.Facing + Last.Facing)).GetForwardVector() *
		           (0.5 * (Body.Speed + Last.Speed) * Dt);
		Last = Body;
		FMurimHeroHairInput Input;
		Input.Dt = Dt;
		Input.ComponentToWorld =
		    FTransform(MurimHeroMath::YawQuat(Body.Facing), PlaceCm + FVector(0.0, 0.0, Body.Rise));
		Hair.Step(Rig, Input, Local, Pose);
	}

	const FMurimHeroRig& Rig;
	FMurimHeroHair Hair;
	FVector PlaceCm = FVector::ZeroVector;
	FBody Last;
	TArray<FTransform> Local;
	TArray<FTransform> Pose;
};

/** How every hair joint turns against the one above: how fast, and how suddenly that changes. */
struct FTurnLog
{
	explicit FTurnLog(const FMurimHeroRig& InRig) : Rig(InRig)
	{
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			if (Rig.Names[Bone].ToString().StartsWith(TEXT("hair_")))
			{
				Bones.Add(Bone);
			}
		}
		Last.Init(FQuat::Identity, Bones.Num());
		LastSpeed.Init(FVector::ZeroVector, Bones.Num());
	}

	void Add(const TArray<FTransform>& Pose, double Sec, double Dt)
	{
		NowSpeed = 0.0;
		for (int32 Index = 0; Index < Bones.Num(); ++Index)
		{
			const int32 Bone = Bones[Index];
			// Seen along the axes of the comb, so that joints with other axes compare.
			const FQuat Now = Pose[Rig.Parents[Bone]].GetRotation().Inverse() * Pose[Bone].GetRotation();
			FQuat Turn = Now * Last[Index].Inverse();
			Turn = Turn.W < 0.0 ? FQuat(-Turn.X, -Turn.Y, -Turn.Z, -Turn.W) : Turn;
			const FVector Axis(Turn.X, Turn.Y, Turn.Z);
			const double Half = Axis.Size();
			const FVector Speed = Axis * (Half < 1.0e-9 ? 2.0 : 2.0 * FMath::Atan2(Half, Turn.W) / Half) *
			                      (FMath::RadiansToDegrees(1.0) / Dt);
			if (Frames >= 1)
			{
				Note(Speed.Size(), Fastest, FastestWhere, Bone, Sec);
				NowSpeed = FMath::Max(NowSpeed, Speed.Size());
			}
			if (Frames >= 2)
			{
				Note(FVector::Dist(Speed, LastSpeed[Index]) / FMath::Max(Dt, FMurimHeroHair::StepSec), Hardest,
				     HardestWhere, Bone, Sec);
			}
			Last[Index] = Now;
			LastSpeed[Index] = Speed;
		}
		++Frames;
	}

	void Note(double Value, double& InOutMost, FString& OutWhere, int32 Bone, double Sec) const
	{
		if (Value > InOutMost)
		{
			InOutMost = Value;
			OutWhere = FString::Printf(TEXT("%s at %.2f s"), *Rig.Names[Bone].ToString(), Sec);
		}
	}

	const FMurimHeroRig& Rig;
	TArray<int32> Bones;
	TArray<FQuat> Last;
	TArray<FVector> LastSpeed;
	double Fastest = 0.0; // Degrees per second
	double Hardest = 0.0; // Degrees per second, per second
	double NowSpeed = 0.0;
	int32 Frames = 0;
	FString FastestWhere;
	FString HardestWhere;
};

/** Her collision capsules as in PHYS_HuaYan. They are the judge here. The solver has a body of its own. */
struct FPart
{
	const TCHAR* Bone;
	FVector A;
	FVector B;
	double RadiusCm;
};

const FPart Parts[] = {{TEXT("spine_05"), {1.0, -6.5, 124.0}, {1.0, 6.0, 124.0}, 9.0},
                       {TEXT("spine_03"), {1.5, -5.5, 109.0}, {1.5, 5.0, 109.0}, 7.5},
                       {TEXT("pelvis"), {1.0, -6.5, 92.0}, {1.0, 6.0, 92.0}, 9.0},
                       {TEXT("neck_01"), {-1.2, -0.3, 138.0}, {0.5, -0.3, 146.0}, 5.2},
                       {TEXT("upperarm_l"), {-1.0, -14.6, 127.0}, {-1.0, -28.0, 108.0}, 4.5},
                       {TEXT("upperarm_r"), {-1.0, 14.0, 127.0}, {-1.0, 27.4, 108.0}, 4.5},
                       {TEXT("lowerarm_l"), {-1.0, -28.6, 107.0}, {4.0, -46.5, 82.0}, 4.2},
                       {TEXT("lowerarm_r"), {-1.0, 28.0, 107.0}, {4.0, 46.0, 82.0}, 4.2}};

/** How far any lock is inside her beyond where it is combed, and the sharpest corner in one beyond the comb. */
struct FShapeLog
{
	explicit FShapeLog(const FMurimHeroRig& InRig) : Rig(InRig)
	{
		Combed.Init(0.0, 1024);
		Bent.Init(0.0, 128);
		Measure(Rig.RefComponent, 0.0, true);
	}

	void Add(const TArray<FTransform>& Pose, double Sec)
	{
		Measure(Pose, Sec, false);
	}

	void Measure(const TArray<FTransform>& Pose, double Sec, bool bComb)
	{
		int32 Spot = 0;
		for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
		{
			const int32 Above = Rig.Parents[Bone];
			if (!Rig.Names[Bone].ToString().StartsWith(TEXT("hair_")) || Rig.Names[Above] == FName(TEXT("head")))
			{
				continue;
			}
			const FVector Here = Pose[Bone].GetLocation();
			const FVector There = Pose[Above].GetLocation();
			for (const FVector& At : {Here, 0.5 * (Here + There)})
			{
				Depth(Pose, At, Spot, Bone, Sec, bComb);
			}
			const int32 Over = Rig.Parents[Above];
			if (Rig.Names[Over] != FName(TEXT("head")))
			{
				const FVector Upper = (There - Pose[Over].GetLocation()).GetSafeNormal();
				const double Bend = FMath::RadiansToDegrees(
				    FMath::Acos(FMath::Clamp(FVector::DotProduct(Upper, (Here - There).GetSafeNormal()), -1.0, 1.0)));
				Bent[Bone] = bComb ? Bend : Bent[Bone];
				Sharpest = FMath::Max(Sharpest, Bend - Bent[Bone]);
			}
		}
	}

	void Depth(const TArray<FTransform>& Pose, const FVector& At, int32& InOutSpot, int32 Bone, double Sec, bool bComb)
	{
		for (const FPart& Part : Parts)
		{
			const int32 Carrier = Rig.Find(Part.Bone);
			const FTransform Moved = Rig.RefComponent[Carrier].Inverse() * Pose[Carrier];
			const FVector A = Moved.TransformPosition(Part.A);
			const FVector Along = Moved.TransformPosition(Part.B) - A;
			const double Share = FMath::Clamp(FVector::DotProduct(At - A, Along) / Along.SizeSquared(), 0.0, 1.0);
			const double Inside = FMath::Max(0.0, Part.RadiusCm - FVector::Dist(At, A + Along * Share));
			double& Rest = Combed[InOutSpot++];
			Rest = bComb ? Inside : Rest;
			if (Inside - Rest > Deepest)
			{
				Deepest = Inside - Rest;
				Where = FString::Printf(TEXT("%s in %s at %.2f s"), *Rig.Names[Bone].ToString(), Part.Bone, Sec);
			}
		}
	}

	const FMurimHeroRig& Rig;
	TArray<double> Combed;
	TArray<double> Bent;
	double Deepest = 0.0;
	double Sharpest = 0.0;
	FString Where;
};

/** The ends of the back's hair, seen from the head. */
FVector EndsFromHead(const FMurimHeroRig& Rig, const TArray<FTransform>& Pose)
{
	FVector Ends = FVector::ZeroVector;
	for (const TCHAR* Name : {TEXT("hair_back_06"), TEXT("hair_backl_06"), TEXT("hair_backr_06")})
	{
		Ends += Pose[Rig.Find(Name)].GetLocation() / 3.0;
	}
	return Ends - Pose[Rig.Head].GetLocation();
}

/** Where the end of the long lock is against her chest, ahead of its comb. */
double AheadCm(const FMurimHeroRig& Rig, const TArray<FTransform>& Pose)
{
	const int32 Chest = Rig.Find(TEXT("spine_05"));
	const FTransform Moved = Pose[Chest].Inverse() * Rig.RefComponent[Chest];
	const int32 End = Rig.Find(TEXT("hair_back_06"));
	return Moved.TransformPosition(Pose[End].GetLocation()).X - Rig.RefComponent[End].GetLocation().X;
}
} // namespace MurimHeroHairTests

/** T-ENG-50: no lock flicks, hooks or sinks into her in any move, at any rate. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroHairSmoothTest, "Murim.Runtime.HeroHair.Smooth", MurimHeroHairTests::Flags)
bool FMurimHeroHairSmoothTest::RunTest(const FString&)
{
	using namespace MurimHeroHairTests;
	const FMurimHeroRig Rig = MakeRig();
	for (int32 Case = 0; Case < 2 * static_cast<int32>(EMove::Count); ++Case)
	{
		const int32 Move = Case / 2;
		const bool bLowArms = Case % 2 != 0;
		for (const bool bSprint : {false, true})
		{
			for (const double Fps : Rates)
			{
				const double Dt = 1.0 / Fps;
				FPlay Play(Rig);
				FTurnLog Turns(Rig);
				FShapeLog Shape(Rig);
				for (int32 Frame = 0; Frame * Dt < 3.0; ++Frame)
				{
					FBody Body = BodyAt(static_cast<EMove>(Move), bSprint, Frame * Dt);
					Body.LetDown = bLowArms ? LowArmsDeg : 0.0;
					Play.Step(Body, Frame == 0 ? 0.0 : Dt);
					Turns.Add(Play.Pose, Frame * Dt, Dt);
					Shape.Add(Play.Pose, Frame * Dt);
				}
				const FString What =
				    FString::Printf(TEXT("%s, %s%s at %.0f fps"), bSprint ? TEXT("Sprint") : TEXT("Jog"),
				                    MoveNames[Move], bLowArms ? TEXT(", arms low") : TEXT(""), Fps);
				AddInfo(FString::Printf(TEXT("%s: a joint turns %.0f degrees/s at most (%s), changes by %.0f a second "
				                             "(%s), %.1f cm inside her (%s), corner %.0f degrees beyond the comb"),
				                        *What, Turns.Fastest, *Turns.FastestWhere, Turns.Hardest, *Turns.HardestWhere,
				                        Shape.Deepest, *Shape.Where, Shape.Sharpest));
				TestTrue(What + TEXT(": the hair moves"), Turns.Fastest > 20.0);
				TestTrue(What + TEXT(": no joint whips"), Turns.Fastest < MostTurnDegPerSec);
				TestTrue(What + TEXT(": no joint flicks"), Turns.Hardest < MostChangeDegPerSec2);
				TestTrue(What + TEXT(": no lock sinks into her"), Shape.Deepest < MostInsideCm);
				TestTrue(What + TEXT(": no lock folds into a hook"), Shape.Sharpest < MostBendDeg);
			}
		}
	}
	return true;
}

/** T-ENG-50: in a corner her chest turns first and the ends of her hair arrive last, alike to either side. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroHairCornerTest, "Murim.Runtime.HeroHair.FollowsInCorners",
                                 MurimHeroHairTests::Flags)
bool FMurimHeroHairCornerTest::RunTest(const FString&)
{
	using namespace MurimHeroHairTests;
	const FMurimHeroRig Rig = MakeRig();
	for (const bool bSprint : {false, true})
	{
		for (const double Fps : Rates)
		{
			double Later[2] = {};
			for (int32 Side = 0; Side < 2; ++Side)
			{
				const double Way = Side == 0 ? 1.0 : -1.0;
				const double Dt = 1.0 / Fps;
				FPlay Play(Rig);
				double ChestSec = -1.0;
				double HairSec = -1.0;
				double Most = 0.0;
				for (int32 Frame = 0; Frame * Dt < EventSec + 0.9; ++Frame)
				{
					const double Sec = Frame * Dt;
					FBody Body = BodyAt(Side == 0 ? EMove::CornerRight : EMove::CornerLeft, bSprint, Sec);
					Body.Twist -= BodyAt(EMove::Start, bSprint, Sec).Twist; // The stride is measured elsewhere
					Body.Arms = 0.0;
					Play.Step(Body, Frame == 0 ? 0.0 : Dt);
					const FVector Ends = EndsFromHead(Rig, Play.Pose);
					const double Chest = (Body.Facing + Body.Twist) * Way;
					const double Hair = Body.Facing * Way + FRotator::NormalizeAxis(MurimHeroMath::YawOf(-Ends)) * Way;
					ChestSec = ChestSec < 0.0 && Chest >= 81.0 ? Sec : ChestSec;
					HairSec = HairSec < 0.0 && Hair >= 81.0 ? Sec : HairSec;
					Most = FMath::Max(Most, Hair);
				}
				Later[Side] = HairSec - ChestSec;
				const FString What =
				    FString::Printf(TEXT("%s corner to the %s at %.0f fps"), bSprint ? TEXT("Sprint") : TEXT("Jog"),
				                    Side == 0 ? TEXT("right") : TEXT("left"), Fps);
				AddInfo(FString::Printf(TEXT("%s: the ends arrive %.3f s after the chest and swing %.1f degrees past"),
				                        *What, Later[Side], Most - 90.0));
				TestTrue(What + TEXT(": both arrive"), ChestSec > 0.0 && HairSec > 0.0);
				TestTrue(What + TEXT(": the hair arrives after the chest"), Later[Side] > 0.05 && Later[Side] < 0.25);
				TestTrue(What + TEXT(": it swings past softly at most"), Most < 90.0 + 12.0);
			}
			TestTrue(FString::Printf(TEXT("Both sides are alike at %.0f fps"), Fps),
			         FMath::Abs(Later[0] - Later[1]) < 1.0 / Fps + 0.02);
		}
	}
	return true;
}

/** T-ENG-50: it trails as she speeds up, comes forward when she stops, and then hangs still. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroHairRestTest, "Murim.Runtime.HeroHair.TrailsAndRests",
                                 MurimHeroHairTests::Flags)
bool FMurimHeroHairRestTest::RunTest(const FString&)
{
	using namespace MurimHeroHairTests;
	const FMurimHeroRig Rig = MakeRig();
	for (const double Fps : Rates)
	{
		const double Dt = 1.0 / Fps;
		const FString At = FString::Printf(TEXT(" at %.0f fps"), Fps);
		FPlay Upright(Rig); // Only her speed changes, so whatever moves the hair is that
		double Behind = 0.0;
		double Forward = 0.0;
		for (int32 Frame = 0; Frame * Dt < 3.5; ++Frame)
		{
			FBody Body;
			Body.Speed = 590.0 * (Over(Frame * Dt, 0.3, 0.38) - Over(Frame * Dt, EventSec, 0.25));
			Upright.Step(Body, Frame == 0 ? 0.0 : Dt);
			const double Ahead = AheadCm(Rig, Upright.Pose);
			Behind = Frame * Dt < EventSec ? FMath::Min(Behind, Ahead) : Behind;
			Forward = Frame * Dt > EventSec ? FMath::Max(Forward, Ahead) : Forward;
		}
		const double Left = FMath::Abs(AheadCm(Rig, Upright.Pose));
		AddInfo(
		    FString::Printf(TEXT("Upright%s: trails %.1f cm, comes %.1f cm ahead of its comb, rests %.2f cm off it"),
		                    *At, -Behind, Forward, Left));
		TestTrue(TEXT("It trails as she speeds up") + At, Behind < -LeastTrailCm && Behind > -MostTrailCm);
		TestTrue(TEXT("It hardly passes its place after the stop") + At, Forward < 2.0);
		TestTrue(TEXT("It comes back to its place") + At, Left < 0.3);

		for (const bool bSprint : {false, true})
		{
			FPlay Play(Rig);
			FTurnLog Turns(Rig);
			double Restless = 0.0;
			for (int32 Frame = 0; Frame * Dt < EventSec + 2.0; ++Frame)
			{
				Play.Step(BodyAt(EMove::Stop, bSprint, Frame * Dt), Frame == 0 ? 0.0 : Dt);
				Turns.Add(Play.Pose, Frame * Dt, Dt);
				Restless = Frame * Dt > EventSec + 1.3 ? FMath::Max(Restless, Turns.NowSpeed) : Restless;
			}
			AddInfo(
			    FString::Printf(TEXT("Stop%s: a second after it a joint still turns %.2f degrees/s"), *At, Restless));
			TestTrue(TEXT("It hangs still after a stop") + At, Restless < 6.0);
		}
	}
	return true;
}

/** T-ENG-50: put down out of a corner or a reversal, her hair hangs as if she had always stood there. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroHairSetDownTest, "Murim.Runtime.HeroHair.SetDownAfresh",
                                 MurimHeroHairTests::Flags)
bool FMurimHeroHairSetDownTest::RunTest(const FString&)
{
	using namespace MurimHeroHairTests;
	const FMurimHeroRig Rig = MakeRig();
	for (const EMove Move : {EMove::CornerRight, EMove::CornerLeft, EMove::TurnBack})
	{
		for (const double Fps : Rates)
		{
			for (const double Since : {0.05, 0.1, 0.2}) // The turn is on its way, and the hair flies
			{
				const double Dt = 1.0 / Fps;
				FPlay Play(Rig);
				const int32 Snap = FMath::RoundToInt32((EventSec + Since) * Fps);
				for (int32 Frame = 0; Frame < Snap; ++Frame)
				{
					Play.Step(BodyAt(Move, true, Frame * Dt), Frame == 0 ? 0.0 : Dt);
				}
				FBody Standing;
				Standing.Facing = 40.0;
				FPlay Fresh(Rig);
				double AtOnce = 0.0;
				double Later = 0.0;
				for (int32 Frame = 0; Frame * Dt < 0.5; ++Frame)
				{
					for (FPlay* Each : {&Play, &Fresh})
					{
						Each->Last = Standing;
						Each->Step(Standing, Frame == 0 ? 0.0 : Dt);
					}
					for (int32 Bone = 0; Bone < Rig.Num(); ++Bone)
					{
						const double Off = FVector::Dist(Play.Pose[Bone].GetLocation(), Fresh.Pose[Bone].GetLocation());
						(Frame == 0 ? AtOnce : Later) = FMath::Max(Frame == 0 ? AtOnce : Later, Off);
					}
				}
				const FString What = FString::Printf(
				    TEXT("Set down %.2f s into a %s at %.0f fps: %.3f cm from a fresh pose, %.3f later"), Since,
				    MoveNames[static_cast<int32>(Move)], Fps, AtOnce, Later);
				AddInfo(What);
				TestTrue(What, AtOnce < 0.01 && Later < 0.01);
			}
		}
	}
	return true;
}

/** T-ENG-50: every rate shows the same hair in every move, and a teleport or first frame leaves nothing to settle. */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroHairSameTest, "Murim.Runtime.HeroHair.SameAtEveryRate",
                                 MurimHeroHairTests::Flags)
bool FMurimHeroHairSameTest::RunTest(const FString&)
{
	using namespace MurimHeroHairTests;
	const FMurimHeroRig Rig = MakeRig();
	const TCHAR* const Ends[] = {TEXT("hair_back_06"), TEXT("hair_outl_06"), TEXT("hair_outr_06"),
	                             TEXT("hair_sidel_05"), TEXT("hair_sider_05")};
	for (int32 Move = 0; Move < static_cast<int32>(EMove::Count); ++Move)
	{
		TArray<FVector> Expected;
		for (const double Fps : {240.0, 120.0, 60.0, 30.0})
		{
			FPlay Play(Rig);
			const int32 Every = FMath::RoundToInt32(Fps / 30.0);
			double Worst = 0.0;
			int32 Sample = 0;
			for (int32 Frame = 0; Frame < FMath::RoundToInt32(3.0 * Fps); ++Frame)
			{
				Play.Step(BodyAt(static_cast<EMove>(Move), true, Frame / Fps), Frame == 0 ? 0.0 : 1.0 / Fps);
				for (int32 Index = 0; Frame % Every == 0 && Index < static_cast<int32>(UE_ARRAY_COUNT(Ends)); ++Index)
				{
					const FVector Now = Play.Pose[Rig.Find(Ends[Index])].GetLocation();
					if (Fps == 240.0)
					{
						Expected.Add(Now);
					}
					else
					{
						Worst = FMath::Max(Worst, FVector::Dist(Now, Expected[Sample++]));
					}
				}
			}
			AddInfo(FString::Printf(TEXT("%s at %.0f fps: ends %.2f cm from where 240 fps has them at worst"),
			                        MoveNames[Move], Fps, Worst));
			TestTrue(FString::Printf(TEXT("%s: the hair hangs alike at %.0f fps"), MoveNames[Move], Fps),
			         Worst < (Fps < 45.0 ? 2.5 : 1.2));
		}
	}

	// In the middle of a sprint, the arms out and the chest down, she is put somewhere else.
	const FBody Leaning = BodyAt(EMove::Start, true, 1.3);
	FPlay Play(Rig);
	Play.Step(Leaning, 0.0);
	FBody Standing = Leaning;
	Standing.Speed = 0.0;
	Play.Last = Standing;
	FTurnLog Turns(Rig);
	FShapeLog Shape(Rig);
	for (int32 Frame = 0; Frame < 60; ++Frame)
	{
		Play.Step(Standing, 1.0 / 60.0);
		Turns.Add(Play.Pose, Frame / 60.0, 1.0 / 60.0);
		Shape.Add(Play.Pose, Frame / 60.0);
	}
	AddInfo(FString::Printf(TEXT("Set down: a joint turns %.2f degrees/s, %.1f cm inside her"), Turns.Fastest,
	                        Shape.Deepest));
	TestTrue(TEXT("Set down, the hair is at rest at once"), Turns.Fastest < 12.0);
	TestTrue(TEXT("Set down, it is clear of her"), Shape.Deepest < MostInsideCm);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

#include "MurimResidentMoveTypes.h"
#include "MurimCoreMath.h"

namespace
{
constexpr int32 MoveCount = static_cast<int32>(EMurimResidentMove::Count);
constexpr int32 ThingCount = static_cast<int32>(EMurimResidentThing::Count);

const TCHAR* const MoveNames[] = {
    TEXT("Idle"),      TEXT("Walk"),        TEXT("Loaded"),    TEXT("Frail"),    TEXT("Snow"),     TEXT("SitDown"),
    TEXT("Sit"),       TEXT("StandUp"),     TEXT("Eat"),       TEXT("LieDown"),  TEXT("Sleep"),    TEXT("GetUp"),
    TEXT("Work"),      TEXT("PickUp"),      TEXT("PutDown"),   TEXT("Sweep"),    TEXT("DoorPush"), TEXT("DoorPull"),
    TEXT("DoorSlide"), TEXT("GestureOut"),  TEXT("Salute"),    TEXT("StumbleF"), TEXT("StumbleB"), TEXT("StumbleL"),
    TEXT("StumbleR"),  TEXT("TakeOff"),     TEXT("PutOn"),     TEXT("Rest"),     TEXT("WalkBare"), TEXT("SitDownBare"),
    TEXT("SitBare"),   TEXT("StandUpBare"), TEXT("FrailBare"), TEXT("SnowBare"),
};
static_assert(UE_ARRAY_COUNT(MoveNames) == MoveCount);

const TCHAR* const ThingNames[] = {TEXT(""),       TEXT("Bowl"), TEXT("Chopsticks"), TEXT("Broom"),
                                   TEXT("Bundle"), TEXT("Left"), TEXT("Right"),      TEXT("Load")};
static_assert(UE_ARRAY_COUNT(ThingNames) == ThingCount);

const TCHAR* const CarrierNames[] = {TEXT("ik_hand_l"), TEXT("ik_hand_r"), TEXT("ik_hand_gun"), TEXT("interaction")};
static_assert(UE_ARRAY_COUNT(CarrierNames) == static_cast<int32>(EMurimResidentCarrier::Count));

using EKind = EMurimResidentKind;
constexpr EKind Kinds[FMurimResidentsConfig::CastSize] = {
    EKind::Labourer,    EKind::Labourer,       EKind::Labourer,       EKind::Den,
    EKind::Shopkeeper,  EKind::Labourer,       EKind::Labourer,       EKind::Shopkeeper,
    EKind::Official,    EKind::Official,       EKind::Official,       EKind::Shopkeeper,
    EKind::Shopkeeper,  EKind::Shopkeeper,     EKind::Fighter,        EKind::Fighter,
    EKind::Householder, EKind::Householder,    EKind::Labourer,       EKind::Labourer,
    EKind::Shopkeeper,  EKind::ShrineAndWatch, EKind::ShrineAndWatch, EKind::ShrineAndWatch,
};

constexpr int32 MostFrames = 1200;
constexpr int32 MostPlants = 8;

bool LiesBetween(double Value, double Least, double Most)
{
	return MurimCoreMath::IsFiniteDouble(Value) && Value >= Least && Value <= Most;
}

/** In order, apart from each other, and for a gait not longer than the cycle. */
bool ArePlantsValid(const TArray<FMurimResidentPlant>& Plants, bool bGait)
{
	if (Plants.Num() > MostPlants || (bGait && Plants.Num() != 1))
	{
		return false;
	}
	double Before = -1.0;
	for (const FMurimResidentPlant& Plant : Plants)
	{
		if (!LiesBetween(Plant.From01, 0.0, 1.0) || !LiesBetween(Plant.To01, Plant.From01, bGait ? 2.0 : 1.0) ||
		    Plant.From01 <= Before)
		{
			return false;
		}
		Before = Plant.To01;
	}
	return !bGait || LiesBetween(Plants[0].To01 - Plants[0].From01, 0.3, 0.9);
}

const TCHAR* FaultOf(const FMurimResidentClipSpec& Clip)
{
	const bool bGait = MurimResidentMoves::IsGait(Clip.Move);
	if (Clip.Move == EMurimResidentMove::Idle || Clip.Move >= EMurimResidentMove::Count)
	{
		return TEXT("move");
	}
	if (Clip.Frames < 2 || Clip.Frames > MostFrames)
	{
		return TEXT("frames");
	}
	if (Clip.bLoop != MurimResidentMoves::IsLoop(Clip.Move))
	{
		return TEXT("loop");
	}
	if (bGait ? !LiesBetween(Clip.CycleCm, 20.0, 200.0) : Clip.CycleCm != 0.0)
	{
		return TEXT("cycleCm");
	}
	if (!LiesBetween(Clip.Aside.From01, 0.0, 1.0) || !LiesBetween(Clip.Aside.To01, Clip.Aside.From01, 1.0))
	{
		return TEXT("aside");
	}
	return ArePlantsValid(Clip.Plant[0], bGait) && ArePlantsValid(Clip.Plant[1], bGait) ? nullptr : TEXT("plant");
}

/** Leaves out clips that are no good or come twice. */
void KeepGoodClips(FMurimResidentMoves& Person, TArray<FString>& Warnings)
{
	TSet<EMurimResidentMove> Seen;
	for (int32 Index = 0; Index < Person.Clips.Num();)
	{
		const FMurimResidentClipSpec& Clip = Person.Clips[Index];
		const TCHAR* Fault = Seen.Contains(Clip.Move) ? TEXT("twice") : FaultOf(Clip);
		if (Fault)
		{
			Warnings.Add(FString::Printf(TEXT("%s %s (%s)"), *FMurimResidentsConfig::NameOf(Person.Id),
			                             MurimResidentMoves::NameOf(Clip.Move), Fault));
			Person.Clips.RemoveAt(Index);
			continue;
		}
		Seen.Add(Clip.Move);
		++Index;
	}
}
} // namespace

const FMurimResidentClipSpec* FMurimResidentMoves::Find(EMurimResidentMove Move) const
{
	return Clips.FindByPredicate([Move](const FMurimResidentClipSpec& Clip) { return Clip.Move == Move; });
}

const FMurimResidentMoves* FMurimResidentMovesConfig::Find(int32 Id) const
{
	return People.FindByPredicate([Id](const FMurimResidentMoves& Person) { return Person.Id == Id; });
}

const TCHAR* MurimResidentMoves::NameOf(EMurimResidentMove Move)
{
	return Move < EMurimResidentMove::Count ? MoveNames[static_cast<int32>(Move)] : TEXT("?");
}

bool MurimResidentMoves::Parse(const FString& Name, EMurimResidentMove& Out)
{
	for (int32 Index = 0; Index < MoveCount; ++Index)
	{
		if (Name.Equals(MoveNames[Index], ESearchCase::CaseSensitive))
		{
			Out = static_cast<EMurimResidentMove>(Index);
			return true;
		}
	}
	return false;
}

const TCHAR* MurimResidentMoves::NameOf(EMurimResidentThing Thing)
{
	return Thing < EMurimResidentThing::Count ? ThingNames[static_cast<int32>(Thing)] : TEXT("");
}

bool MurimResidentMoves::Parse(const FString& Name, EMurimResidentThing& Out)
{
	for (int32 Index = 1; Index < ThingCount; ++Index)
	{
		if (Name.Equals(ThingNames[Index], ESearchCase::CaseSensitive))
		{
			Out = static_cast<EMurimResidentThing>(Index);
			return true;
		}
	}
	return false;
}

const TCHAR* MurimResidentMoves::JointOf(EMurimResidentCarrier Carrier)
{
	return Carrier < EMurimResidentCarrier::Count ? CarrierNames[static_cast<int32>(Carrier)] : TEXT("");
}

bool MurimResidentMoves::IsGait(EMurimResidentMove Move)
{
	switch (Move)
	{
	case EMurimResidentMove::Walk:
	case EMurimResidentMove::Loaded:
	case EMurimResidentMove::Frail:
	case EMurimResidentMove::Snow:
	case EMurimResidentMove::WalkBare:
	case EMurimResidentMove::FrailBare:
	case EMurimResidentMove::SnowBare:
		return true;
	default:
		return false;
	}
}

EMurimResidentMove MurimResidentMoves::WithThings(EMurimResidentMove Move)
{
	switch (Move)
	{
	case EMurimResidentMove::WalkBare:
		return EMurimResidentMove::Walk;
	case EMurimResidentMove::FrailBare:
		return EMurimResidentMove::Frail;
	case EMurimResidentMove::SnowBare:
		return EMurimResidentMove::Snow;
	default:
		return Move;
	}
}

bool MurimResidentMoves::IsLoop(EMurimResidentMove Move)
{
	return IsGait(Move) || Move == EMurimResidentMove::Idle || Move == EMurimResidentMove::Sit ||
	       Move == EMurimResidentMove::Eat || Move == EMurimResidentMove::Sleep || Move == EMurimResidentMove::Work ||
	       Move == EMurimResidentMove::Sweep || Move == EMurimResidentMove::GestureOut ||
	       Move == EMurimResidentMove::Rest || Move == EMurimResidentMove::SitBare;
}

EMurimResidentKind MurimResidentMoves::KindOf(int32 Id)
{
	return Id >= 1 && Id <= FMurimResidentsConfig::CastSize ? Kinds[Id - 1] : EMurimResidentKind::Labourer;
}

double MurimResidentMoves::PaceCmPerSec(EMurimResidentMove Gait, bool bLoaded)
{
	switch (Gait)
	{
	case EMurimResidentMove::Loaded:
		return 100.0;
	case EMurimResidentMove::Frail:
	case EMurimResidentMove::FrailBare:
		return 60.0;
	case EMurimResidentMove::Snow:
	case EMurimResidentMove::SnowBare:
		return bLoaded ? 80.0 : 110.0;
	default:
		return 140.0;
	}
}

FMurimConfigValidationResult MurimResidentMoves::Validate(FMurimResidentMovesConfig& Config)
{
	FMurimConfigValidationResult Out;
	if (Config.SchemaVersion != 1)
	{
		Config.People.Reset();
		Out.bValid = false;
		Out.Warnings.Add(TEXT("schemaVersion is not 1"));
		return Out;
	}
	TSet<int32> Seen;
	for (int32 Index = 0; Index < Config.People.Num();)
	{
		FMurimResidentMoves& Person = Config.People[Index];
		const TCHAR* Fault = nullptr;
		if (!Person.Unreadable.IsEmpty())
		{
			Fault = *Person.Unreadable;
		}
		else if (Person.Id < 1 || Person.Id > FMurimResidentsConfig::CastSize)
		{
			Fault = TEXT("id");
		}
		else if (Seen.Contains(Person.Id))
		{
			Fault = TEXT("id twice");
		}
		else if (!LiesBetween(Person.SeatBackCm, 5.0, 100.0))
		{
			Fault = TEXT("seatBackCm");
		}
		else if (!LiesBetween(Person.FeetCm[0], -30.0, 30.0) || !LiesBetween(Person.FeetCm[1], -30.0, 30.0))
		{
			Fault = TEXT("feetCm");
		}
		else if (!LiesBetween(Person.BedAheadCm, -150.0, 0.0) || !LiesBetween(Person.BedRightCm, -100.0, 100.0))
		{
			Fault = TEXT("bedCm");
		}
		if (Fault)
		{
			Out.Warnings.Add(
			    FString::Printf(TEXT("row %d %s (%s)"), Index, *FMurimResidentsConfig::NameOf(Person.Id), Fault));
			Config.People.RemoveAt(Index, EAllowShrinking::No);
			continue;
		}
		Seen.Add(Person.Id);
		KeepGoodClips(Person, Out.Warnings);
		++Index;
	}
	return Out;
}

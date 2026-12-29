#include "MurimResidentAttentionModel.h"
#include "MurimCoreMath.h"

namespace
{
constexpr double KeepPlaceCm = 60.0; // Somebody else has to be nearer by this much to take a place
constexpr double NoticeLeastSec = 0.10; // Three heads do not move at the same moment
constexpr double NoticeMostSec = 0.70;
} // namespace

FMurimResidentAttentionModel::FMurimResidentAttentionModel(const FMurimResidentAttentionConfig& InConfig)
    : Config(InConfig)
{
}

void FMurimResidentAttentionModel::Configure(const FMurimResidentAttentionConfig& InConfig)
{
	Config = InConfig;
}

void FMurimResidentAttentionModel::Reset(int32 Count, uint64 Seed)
{
	People.Reset();
	People.SetNum(FMath::Max(0, Count));
	Rng.Reset(Seed);
}

double FMurimResidentAttentionModel::Between(double Least, double Most)
{
	return Least + (Most - Least) * Rng.NextDouble01();
}

int32 FMurimResidentAttentionModel::CountLooking() const
{
	int32 Count = 0;
	for (const FPerson& Person : People)
	{
		Count += Person.State == EState::Looks ? 1 : 0;
	}
	return Count;
}

bool FMurimResidentAttentionModel::CouldNotice(const FMurimResidentSight& Sight) const
{
	return MurimCoreMath::IsFiniteDouble(Sight.DistanceCm) && MurimCoreMath::IsFiniteDouble(Sight.OffDeg) &&
	       Sight.DistanceCm <= Config.NoticeCm && FMath::Abs(Sight.OffDeg) <= Config.HalfViewDeg;
}

void FMurimResidentAttentionModel::Step(double DeltaSeconds, const TArray<FMurimResidentSight>& Sights)
{
	if (!MurimCoreMath::IsFiniteDouble(DeltaSeconds) || DeltaSeconds <= 0.0)
	{
		return;
	}
	PickNearest(Sights);
	for (FPerson& Person : People)
	{
		StepPerson(Person, DeltaSeconds);
	}
}

/** The nearest who can see her. Whoever has a place keeps it until another is clearly nearer. */
void FMurimResidentAttentionModel::PickNearest(const TArray<FMurimResidentSight>& Sights)
{
	TArray<bool> bWasNear;
	for (FPerson& Person : People)
	{
		bWasNear.Add(Person.bNear);
		Person.bNear = false;
	}
	for (int32 Place = 0; Place < Config.MaxLookers; ++Place)
	{
		int32 Best = INDEX_NONE;
		double BestCm = 0.0;
		for (int32 Index = 0; Index < People.Num() && Index < Sights.Num(); ++Index)
		{
			const double Cm = Sights[Index].DistanceCm - (bWasNear[Index] ? KeepPlaceCm : 0.0);
			const bool bCan = !People[Index].bNear && Sights[Index].bClear && CouldNotice(Sights[Index]);
			if (bCan && (Best == INDEX_NONE || Cm < BestCm))
			{
				Best = Index;
				BestCm = Cm;
			}
		}
		if (Best == INDEX_NONE)
		{
			return;
		}
		People[Best].bNear = true;
	}
}

void FMurimResidentAttentionModel::StepPerson(FPerson& Person, double DeltaSeconds)
{
	Person.LeftSec -= DeltaSeconds;
	switch (Person.State)
	{
	case EState::Free:
		if (Person.bNear)
		{
			Person.State = EState::Notices;
			Person.LeftSec = Between(NoticeLeastSec, NoticeMostSec);
		}
		break;
	case EState::Notices:
		if (!Person.bNear)
		{
			Person.State = EState::Free;
		}
		else if (Person.LeftSec <= 0.0)
		{
			Person.State = EState::Looks;
			Person.LeftSec = Between(Config.LookMinSec, Config.LookMaxSec);
		}
		break;
	case EState::Looks:
		if (!Person.bNear || Person.LeftSec <= 0.0)
		{
			Person.State = EState::Rests;
			Person.LeftSec = Between(Config.RestMinSec, Config.RestMaxSec);
		}
		break;
	case EState::Rests:
		if (Person.LeftSec <= 0.0)
		{
			Person.State = EState::Free;
		}
		break;
	}
}
